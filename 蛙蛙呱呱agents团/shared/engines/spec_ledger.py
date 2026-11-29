# -*- coding: utf-8 -*-
"""L04 领域规格账本共享内核（SpecLedgerCore）。

收敛来源：11 个角色的 `engines/spec_ledger.py`（约 2728 行、最高相似度 0.898）。
它们共享同一套底层机制：从角色目录定位 `*_SPEC.md` 单一信任源、读取与解析
（JSON 围栏 / Markdown 表格）、版本与 SHA256 指纹、门禁阈值比较、校验结果
信封、快照导出与 JSON/Markdown 落盘。

设计约定（与 `shared/engines/telemetry_watchdog.TelemetryCore`、
`shared/engines/session_memory.SessionMemoryCore` 一致）：
  - 公共语义全部以 `_` 开头的方法提供，不污染角色类对外暴露的 API；
  - 角色差异通过类属性配置（ROLE / LAYER / SPEC_NAME / VERSION / ROLE_TITLE /
    KPIS / GATES），默认值与角色原实现一致；
  - 角色文件保留原类名、原函数名、原构造签名与领域门禁逻辑；只有可逐字复现
    的通用机制下沉到本类，领域语义不做泛化，避免改变行为。

说明：这一族 `spec_ledger` 实际承载的是「规格账本解析 + 发布门禁裁决 + 快照
导出」，并不存在条目 CRUD / 业务状态流转语义；因此内核只收敛真实共享的
加载 / 版本与哈希 / 阈值校验 / 落盘能力，不臆造未使用的状态机。
"""
from __future__ import annotations

import copy
import datetime
import hashlib
import json
import os
import re
import sys
from typing import Any, Dict, Generator, List, Optional

_JSON_FENCE_RE = re.compile(r"```json[ \t]*\r?\n(.*?)```", re.DOTALL)


class SpecLedgerCore:
    """参数化规格账本内核：路径 / 读取 / 解析 / 指纹 / 门禁比较 / 落盘。"""

    # ------------------------------------------------------------------ #
    # 角色参数（子类覆盖；等价于旧文件里的模块级常量）
    # ------------------------------------------------------------------ #
    ROLE: str = "shared"
    LAYER: str = "L04"
    SPEC_NAME: Optional[str] = None

    # 静态文档账本族（r15 / r16 / r17）用到的声明式口径
    VERSION: str = ""
    ROLE_TITLE: str = ""
    KPIS: Dict[str, Any] = {}
    GATES: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------ #
    # 角色目录 / 规格路径
    # ------------------------------------------------------------------ #
    @classmethod
    def _module_file(cls) -> Optional[str]:
        module = sys.modules.get(cls.__module__)
        path = getattr(module, "__file__", None)
        return os.path.abspath(path) if path else None

    @classmethod
    def _role_root(cls) -> str:
        """从角色适配器模块位置推导角色目录（`engines/` 的上一级）。"""
        path = cls._module_file()
        if path:
            return os.path.dirname(os.path.dirname(path))
        return os.path.abspath(os.getcwd())

    @classmethod
    def _default_spec_path(cls) -> Optional[str]:
        if not cls.SPEC_NAME:
            return None
        return os.path.join(cls._role_root(), cls.SPEC_NAME)

    # ------------------------------------------------------------------ #
    # 文件 / 目录
    # ------------------------------------------------------------------ #
    @staticmethod
    def _exists(path: str) -> bool:
        return os.path.exists(path)

    @staticmethod
    def _read_text(path: str, errors: Optional[str] = None) -> str:
        if errors is None:
            with open(path, "r", encoding="utf-8") as fh:
                return fh.read()
        with open(path, "r", encoding="utf-8", errors=errors) as fh:
            return fh.read()

    @staticmethod
    def _read_bytes(path: str) -> bytes:
        with open(path, "rb") as fh:
            return fh.read()

    @staticmethod
    def _write_text(path: str, text: str, newline: bool = False) -> None:
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
            if newline:
                fh.write("\n")

    @staticmethod
    def _write_json(path: str, payload: Any, indent: int = 2) -> None:
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=indent)

    # ------------------------------------------------------------------ #
    # 版本指纹 / 时间戳
    # ------------------------------------------------------------------ #
    @staticmethod
    def _sha256_bytes(raw: bytes) -> str:
        return hashlib.sha256(raw).hexdigest()

    @classmethod
    def _sha256_file(cls, path: str) -> str:
        return cls._sha256_bytes(cls._read_bytes(path))

    @staticmethod
    def _iso_now(timespec: Optional[str] = None) -> str:
        now = datetime.datetime.now()
        return now.isoformat() if timespec is None else now.isoformat(timespec=timespec)

    # ------------------------------------------------------------------ #
    # 解析辅助
    # ------------------------------------------------------------------ #
    @staticmethod
    def _extract_json_fence(text: str, pattern: Optional[re.Pattern] = None
                            ) -> Optional[str]:
        """提取第一个 ```json 围栏块内容；不可用返回 None。"""
        match = (pattern or _JSON_FENCE_RE).search(text)
        return match.group(1) if match else None

    @staticmethod
    def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        """递归合并：标量与列表以 override 为准，字典逐键下沉合并。"""
        merged = copy.deepcopy(base)
        for key, value in override.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key] = SpecLedgerCore._deep_merge(merged[key], value)
            else:
                merged[key] = copy.deepcopy(value)
        return merged

    @staticmethod
    def _as_float(value: Any) -> Optional[float]:
        """安全转 float；不可比较时返回 None（不伪造数据）。"""
        if isinstance(value, bool):
            return float(value)
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _gate_ok(numeric: Optional[float], threshold: Optional[float],
                 rule: str = "min") -> bool:
        """声明式门禁比较：max 为上限，其余按 min 下限保守处理。"""
        if threshold is None or numeric is None:
            return False
        if rule == "max":
            return numeric <= threshold
        return numeric >= threshold

    @staticmethod
    def _scalar_strings(obj: Any, skip_keys: tuple = ()) -> Generator[str, None, None]:
        """深度遍历工件中的字符串叶子（跳过审计字段）。"""
        if isinstance(obj, str):
            yield obj
        elif isinstance(obj, dict):
            for key, value in obj.items():
                if key in skip_keys:
                    continue
                yield from SpecLedgerCore._scalar_strings(value, skip_keys)
        elif isinstance(obj, (list, tuple)):
            for value in obj:
                yield from SpecLedgerCore._scalar_strings(value, skip_keys)

    # ------------------------------------------------------------------ #
    # Markdown 表格解析（r18 族）
    # ------------------------------------------------------------------ #
    @staticmethod
    def _split_table_row(line: str) -> List[str]:
        return [c.strip() for c in line.strip().strip("|").split("|")]

    @staticmethod
    def _is_table_sep(line: str) -> bool:
        return bool(re.match(r"^\|[\s:\-|]+\|$", line.strip()))

    @staticmethod
    def _section_lines(text: str, heading: str) -> List[str]:
        lines = text.splitlines()
        out: List[str] = []
        inside = False
        for line in lines:
            if line.startswith("## "):
                inside = heading in line
                continue
            if inside:
                out.append(line)
        return out

    @classmethod
    def _table_rows(cls, lines: List[str]) -> List[List[str]]:
        rows: List[List[str]] = []
        seen_table = False
        for line in lines:
            if line.strip().startswith("|"):
                if cls._is_table_sep(line):
                    seen_table = True
                    continue
                cells = cls._split_table_row(line)
                if not seen_table:
                    continue  # 表头
                if cells and any(cells):
                    rows.append(cells)
            else:
                seen_table = False
        return rows

    @staticmethod
    def _parse_target(cell: str) -> Dict[str, Any]:
        """解析 `≥ 99.5%` / `≤ 15 min` / `= 100%` → 算子 + 数值 + 单位。"""
        m = re.search(r"(≥|<=|≤|<|>|=)\s*([\d.]+)\s*(%|min|小时|h|天)?", cell)
        if not m:
            return {"op": "=", "value": 0.0, "unit": "", "raw": cell}
        op = {"<=": "≤", "<": "≤", ">": "≥", ">=": "≥"}.get(m.group(1), m.group(1))
        value = float(m.group(2))
        unit = m.group(3) or ""
        return {"op": op, "value": value, "unit": unit, "raw": cell.strip()}

    # ------------------------------------------------------------------ #
    # 静态规格账本装载（r13 / r14 / r15 / r16 / r17 的公共语义）
    # ------------------------------------------------------------------ #
    def _init_static_ledger(self, spec_file: str) -> None:
        """r13 / r14：构造时保存路径并立即装载一次。"""
        self.spec_file = spec_file
        self.raw_content = ""
        self.spec_data = self.load_spec()

    def _load_static_spec(self, spec_file: str, spec_data: Dict[str, Any],
                          fallback_fn) -> Dict[str, Any]:
        """r13 / r14：文件缺失或读取失败回退内置口径，否则返回声明式规格。"""
        if not self._exists(spec_file):
            return fallback_fn()
        try:
            self.raw_content = self._read_text(spec_file)
        except Exception:  # noqa: BLE001 - 旧实现一律吞掉读取异常
            return fallback_fn()
        return copy.deepcopy(spec_data)

    def _load_static_doc_spec(self) -> Dict[str, Any]:
        """r15 / r16 / r17：读取文档并装配 KPI / 8 维门禁账本。"""
        if not os.path.exists(self.spec_file):
            raise FileNotFoundError(f"找不到统一规格账本: {self.spec_file}")
        content = self._read_text(self.spec_file)
        gates = copy.deepcopy(self.GATES)
        return {
            "spec_file": os.path.basename(self.spec_file),
            "version": self.VERSION,
            "role": self.ROLE_TITLE,
            "north_star_kpis": copy.deepcopy(self.KPIS),
            "gates_count": len(gates),
            "gates": gates,
            "raw_size": len(content),
        }
