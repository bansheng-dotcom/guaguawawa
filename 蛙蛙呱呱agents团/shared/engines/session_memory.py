# -*- coding: utf-8 -*-
"""L09 共享会话记忆内核（SessionMemoryCore）。

收敛来源：16 个角色的 `engines/session_memory.py`（合计约 3442 行、最高相似度
0.946）。它们共享同一套底层机制：会话状态 JSON/JSONL 落盘、角色 workspace
路径解析、会话标识与时间戳、上下文裁剪与 token 预算估算、快照归档。

设计约定（与 `shared/engines/telemetry_watchdog.TelemetryCore` 一致）：
  - 公共语义全部以 `_` 开头的方法提供，不污染角色类对外暴露的 API；
  - 角色差异通过类属性配置（ROLE / STORE_NAME / SESSION_ID / ID_PREFIX /
    MAX_TURNS / MAX_CHARS / TOKEN_BUDGET / SNAPSHOT_KEEP 等），默认值与角色
    原实现一致；
  - 角色文件只保留原类名、原方法名、原构造签名与领域消歧规则（领域语义不做
    泛化，避免改变行为）；
  - `SlotSnapshotMemory` / `ContextSnapshotStore` 承载两族确定性最高的公共
    状态机，其余角色直接继承 `SessionMemoryCore` 并使用底层工具。
"""
from __future__ import annotations

import copy
import datetime
import json
import math
import os
import sys
import time
import uuid
from typing import Any, Dict, Iterable, List, Optional

from core.base.workspace import role_workspace

_UNSET = object()


class SessionMemoryCore:
    """参数化会话记忆内核：路径 / JSON(JSONL) / 时间戳 / 裁剪 / 预算 / 归档。"""

    # ------------------------------------------------------------------ #
    # 角色参数（子类覆盖；等价于旧文件里的模块级常量）
    # ------------------------------------------------------------------ #
    ROLE: str = "shared"
    LAYER: str = "L09"
    STORE_NAME: str = "session_state.json"
    SESSION_ID: str = "default_session"
    ID_PREFIX: str = "sess_"
    ID_LENGTH: int = 8
    MAX_TURNS: int = 0          # >0 时保留最近 N 轮
    MAX_CHARS: int = 0          # >0 时单条上下文截断到 N 字符
    TOKEN_BUDGET: int = 0       # >0 时作为 token 预算上限（估算用）
    CHARS_PER_TOKEN: int = 4
    SNAPSHOT_KEEP: int = 0      # >0 时快照只保留最近 N 条
    JSON_INDENT: int = 2

    # ------------------------------------------------------------------ #
    # 角色目录 / 路径
    # ------------------------------------------------------------------ #
    @classmethod
    def _role_dir(cls) -> str:
        """从角色适配器模块位置推导角色目录（`engines/` 的上一级）。"""
        module = sys.modules.get(cls.__module__)
        path = getattr(module, "__file__", None)
        if path:
            return os.path.dirname(os.path.dirname(os.path.abspath(path)))
        return os.path.abspath(os.getcwd())

    @classmethod
    def _role_workspace(cls, *parts: str) -> str:
        base = role_workspace(cls._role_dir())
        return os.path.join(base, *parts) if parts else base

    @classmethod
    def _default_store_path(cls, *parts: str) -> str:
        return cls._role_workspace(*(parts or (cls.STORE_NAME,)))

    @staticmethod
    def _ensure_parent(path: str) -> None:
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)

    # ------------------------------------------------------------------ #
    # JSON / JSONL 落盘
    # ------------------------------------------------------------------ #
    @staticmethod
    def _read_json_loose(path: str, fallback: Any) -> Any:
        """读取 JSON；缺失 / 损坏时回落 fallback（保留旧实现的宽松语义）。"""
        if not os.path.exists(path):
            return fallback
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:  # noqa: BLE001 - 旧实现一律吞掉读取异常
            return fallback

    @staticmethod
    def _load_json(path: str, default: Any = None) -> Any:
        if not os.path.isfile(path):
            return default
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:  # noqa: BLE001
            return default

    @classmethod
    def _write_json(cls, path: str, data: Any, indent: Optional[int] = None,
                    newline: bool = False, swallow: bool = False) -> None:
        indent = cls.JSON_INDENT if indent is None else indent
        try:
            cls._ensure_parent(path)
            payload = json.dumps(data, ensure_ascii=False, indent=indent)
            if newline:
                payload += "\n"
            with open(path, "w", encoding="utf-8",
                      newline="\n" if newline else None) as fh:
                fh.write(payload)
        except Exception:  # noqa: BLE001 - 是否吞掉由调用方决定
            if not swallow:
                raise

    @classmethod
    def _atomic_write_json(cls, path: str, data: Any, indent: Optional[int] = None,
                           newline: bool = False) -> None:
        """同目录临时文件 + os.replace 原子写。"""
        cls._ensure_parent(path)
        indent = cls.JSON_INDENT if indent is None else indent
        payload = json.dumps(data, ensure_ascii=False, indent=indent)
        if newline:
            payload += "\n"
        tmp = f"{path}.tmp_{os.getpid()}"
        with open(tmp, "w", encoding="utf-8",
                  newline="\n" if newline else None) as fh:
            fh.write(payload)
        os.replace(tmp, path)

    @classmethod
    def _atomic_write_with_fallback(cls, path: str, data: Any,
                                    fallback_dir: Optional[str] = None,
                                    indent: Optional[int] = None,
                                    newline: bool = True) -> None:
        """原子写；目标目录不可写时退回 fallback_dir 再直接写目标文件。"""
        indent = cls.JSON_INDENT if indent is None else indent
        payload = json.dumps(data, ensure_ascii=False, indent=indent)
        if newline:
            payload += "\n"
        target_dir = os.path.dirname(os.path.abspath(path)) or "."
        os.makedirs(target_dir, exist_ok=True)
        tmp = os.path.join(target_dir, f".session_{os.getpid()}.json.tmp")
        try:
            with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(payload)
            os.replace(tmp, path)
        except OSError:
            tmp = os.path.join(fallback_dir or target_dir,
                               f"session_{os.getpid()}.json.tmp")
            cls._ensure_parent(tmp)
            with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(payload)
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(payload)
            try:
                os.remove(tmp)
            except OSError:
                pass

    @staticmethod
    def _read_jsonl(path: str, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        if not path or not os.path.exists(path):
            return []
        rows: List[Dict[str, Any]] = []
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
        return rows[-limit:] if limit else rows

    @classmethod
    def _append_jsonl(cls, path: str, record: Dict[str, Any]) -> Dict[str, Any]:
        cls._ensure_parent(path)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record

    # ------------------------------------------------------------------ #
    # 会话标识 / 时间戳
    # ------------------------------------------------------------------ #
    @classmethod
    def _make_session_id(cls, prefix: Optional[str] = None,
                         length: Optional[int] = None) -> str:
        prefix = cls.ID_PREFIX if prefix is None else prefix
        length = cls.ID_LENGTH if length is None else int(length)
        return f"{prefix}{uuid.uuid4().hex[:length]}"

    @staticmethod
    def _now_ts() -> float:
        return time.time()

    @staticmethod
    def _stamp(fmt: str = "%Y-%m-%dT%H:%M:%S") -> str:
        return time.strftime(fmt, time.localtime())

    @staticmethod
    def _ms_stamp() -> int:
        return int(time.time() * 1000)

    @staticmethod
    def _iso_now(timespec: Optional[str] = None) -> str:
        now = datetime.datetime.now()
        return now.isoformat() if timespec is None else now.isoformat(timespec=timespec)

    # ------------------------------------------------------------------ #
    # 上下文裁剪 / token 预算 / 归档
    # ------------------------------------------------------------------ #
    @classmethod
    def _estimate_tokens(cls, text: Any, chars_per_token: Optional[int] = None) -> int:
        text = "" if text is None else str(text)
        if not text:
            return 0
        ratio = cls.CHARS_PER_TOKEN if chars_per_token is None else int(chars_per_token)
        return max(1, int(math.ceil(len(text) / float(ratio or 1))))

    @classmethod
    def _truncate_text(cls, text: Any, max_chars: Optional[int] = None,
                       suffix: str = "…") -> str:
        text = "" if text is None else str(text)
        limit = cls.MAX_CHARS if max_chars is None else int(max_chars)
        if limit <= 0 or len(text) <= limit:
            return text
        if suffix and limit > len(suffix):
            return text[: limit - len(suffix)] + suffix
        return text[:limit]

    @classmethod
    def _trim_turns(cls, turns: Optional[Iterable[Any]],
                    max_turns: Optional[int] = None) -> List[Any]:
        items = list(turns or [])
        limit = cls.MAX_TURNS if max_turns is None else int(max_turns)
        return items[-limit:] if limit > 0 else items

    @classmethod
    def _trim_snapshot_list(cls, snapshots: List[Any],
                            keep: Optional[int] = None) -> List[Any]:
        limit = cls.SNAPSHOT_KEEP if keep is None else int(keep)
        if limit > 0 and len(snapshots) > limit:
            del snapshots[:-limit]
        return snapshots

    @classmethod
    def _archive_records(cls, archive_path: str, records: Any,
                         indent: Optional[int] = None) -> str:
        """整体归档：把记录列表写入归档 JSON 文件。"""
        cls._write_json(archive_path, records, indent=indent)
        return archive_path

    @classmethod
    def _archive_jsonl(cls, archive_path: str, record: Dict[str, Any]) -> Dict[str, Any]:
        """逐条归档：追加一条带时间戳的记录到归档 JSONL。"""
        entry = {"archived_at": cls._stamp()}
        entry.update(record)
        return cls._append_jsonl(archive_path, entry)


class SlotSnapshotMemory(SessionMemoryCore):
    """槽位 + 快照字典族（r11 / r12）：轮次记录、快照列表与一键回滚。"""

    DEFAULT_SLOTS: Dict[str, Any] = {}
    VERSION: str = "1.0.0"

    def __init__(self, state_file: Optional[str] = None,
                 session_id: Optional[str] = None) -> None:
        if not state_file:
            state_file = self._default_store_path()
        self.state_file = state_file
        self.session_id = self.SESSION_ID if session_id is None else session_id
        self.current_state: Dict[str, Any] = {
            "session_id": self.session_id,
            "version": self.VERSION,
            "slots": copy.deepcopy(self.DEFAULT_SLOTS),
            "turn_count": 0,
            "current_snapshot_id": None,
            "history": [],
            "snapshots": {},
        }
        self.load()

    def load(self) -> None:
        """从持久化文件加载会话状态。"""
        data = self._read_json_loose(self.state_file, _UNSET)
        if isinstance(data, dict):
            self.current_state.update(data)

    def save(self) -> None:
        """将当前会话状态持久化至文件。"""
        self._write_json(self.state_file, self.current_state)

    def record_turn(self, user_query: str, slot_updates: Dict[str, Any]) -> str:
        """记录一轮交互，更新槽位并生成版本快照。"""
        self.current_state["turn_count"] += 1
        for key, value in slot_updates.items():
            self.current_state["slots"][key] = value

        turn_id = f"turn_{self.current_state['turn_count']:03d}"
        now_str = self._stamp()

        turn_entry = {
            "turn_id": turn_id,
            "query": user_query,
            "updated_slots": slot_updates,
            "timestamp": now_str,
        }
        self.current_state["history"].append(turn_entry)

        snap_id = f"snap_{self._ms_stamp()}"
        self.current_state["snapshots"][snap_id] = {
            "snapshot_id": snap_id,
            "turn_id": turn_id,
            "slots": copy.deepcopy(self.current_state["slots"]),
            "timestamp": now_str,
            "query": user_query,
        }
        self.current_state["current_snapshot_id"] = snap_id
        self.save()
        return snap_id

    def list_snapshots(self) -> List[Dict[str, Any]]:
        """获取所有历史版本快照列表。"""
        return list(self.current_state.get("snapshots", {}).values())

    def rollback(self, snapshot_id: str) -> bool:
        """一键回滚到指定的快照版本。"""
        if snapshot_id in self.current_state.get("snapshots", {}):
            target_snap = self.current_state["snapshots"][snapshot_id]
            self.current_state["slots"] = copy.deepcopy(target_snap["slots"])
            self.current_state["current_snapshot_id"] = snapshot_id
            self.save()
            return True
        return False


class ContextSnapshotStore(SessionMemoryCore):
    """当前上下文 + 快照链族（r15 / r16 / r17）：快照节点、默认回退策略。"""

    DEFAULT_STATE: Dict[str, Any] = {}
    FALLBACK_STATE: Dict[str, Any] = {"snapshots": []}
    ROLLBACK_PICK: str = "latest"   # latest | previous

    def __init__(self, storage_path: str) -> None:
        self.storage_path = storage_path
        self._ensure_storage()

    def _initial_state(self) -> Dict[str, Any]:
        """初始状态（子类可覆盖以注入动态时间戳等字段）。"""
        return copy.deepcopy(self.DEFAULT_STATE)

    def _ensure_storage(self) -> None:
        os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
        if not os.path.exists(self.storage_path):
            self.save_state(self._initial_state())

    def load_state(self) -> Dict[str, Any]:
        """读取持久化会话记忆。"""
        return self._read_json_loose(self.storage_path,
                                     copy.deepcopy(self.FALLBACK_STATE))

    def save_state(self, state: Dict[str, Any]) -> None:
        """保存状态至 session_state.json。"""
        self._write_json(self.storage_path, state)

    def record_snapshot(self, label: str, data: Dict[str, Any]) -> str:
        """创建历史状态快照节点，支持版本回退。"""
        state = self.load_state()
        snapshot_id = f"snap_{self._stamp('%Y%m%d_%H%M%S')}_{len(state.get('snapshots', []))}"
        snapshot_entry = {
            "snapshot_id": snapshot_id,
            "label": label,
            "created_at": self._iso_now(),
            "data": copy.deepcopy(data),
        }
        state.setdefault("snapshots", []).append(snapshot_entry)
        state["current_context"] = copy.deepcopy(data)
        state["last_active"] = self._iso_now()
        self.save_state(state)
        return snapshot_id

    def rollback(self, snapshot_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """回退到指定快照，若未传 snapshot_id 则按角色策略回退。"""
        state = self.load_state()
        snaps = state.get("snapshots", [])
        if not snaps:
            return None

        target = None
        if snapshot_id:
            for snap in snaps:
                if snap["snapshot_id"] == snapshot_id:
                    target = snap
                    break
        elif self.ROLLBACK_PICK == "previous":
            target = snaps[-2] if len(snaps) >= 2 else snaps[-1]
        else:
            target = snaps[-1]

        if target:
            state["current_context"] = copy.deepcopy(target["data"])
            self.save_state(state)
            return target["data"]
        return None
