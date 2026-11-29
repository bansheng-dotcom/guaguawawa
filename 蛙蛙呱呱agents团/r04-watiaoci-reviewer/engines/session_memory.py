# -*- coding: utf-8 -*-
"""L09 会话记忆层（r04 薄适配器）：持久化会话状态与代词消歧引擎。

对标开源标杆：letta-ai/letta (formerly MemGPT)、langchain-ai/langgraph。
JSON 落盘 / 时间戳 / 角色路径由 `shared.engines.session_memory.SessionMemoryCore`
承载；本文件保留原类名 `ReviewSessionMemory`、原方法签名与审查领域消歧规则。
"""
from __future__ import annotations

import os
import sys
from typing import Any, Dict, List, Optional

from core.base.workspace import role_workspace  # noqa: E402

_here = os.path.dirname(os.path.abspath(__file__))
_role = os.path.dirname(_here)
_agents = os.path.dirname(_role)
for _p in (_here, _role, _agents):
    if _p not in sys.path:
        sys.path.append(_p)

from shared.engines.session_memory import SessionMemoryCore  # noqa: E402


class ReviewSessionMemory(SessionMemoryCore):
    """持久化审查会话状态管理器"""

    ROLE = "r04"

    def __init__(self, storage_path: Optional[str] = None) -> None:
        if storage_path is None:
            here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            storage_path = os.path.join(role_workspace(here), "session_state.json")
            os.makedirs(os.path.dirname(storage_path), exist_ok=True)
        self.storage_path = storage_path
        self.state: Dict[str, Any] = self._load()

    def _load(self) -> Dict[str, Any]:
        return self._read_json_loose(self.storage_path, {
            "current_session_id": "sess_default",
            "last_action": None,
            "last_target": None,
            "last_findings": [],
            "last_verdict": None,
            "history_snapshots": [],
        })

    def save(self) -> None:
        self._write_json(self.storage_path, self.state, swallow=True)

    def record_round(self, action: str, target: str, verdict: str, findings: List[Dict[str, Any]], meta: Optional[Dict[str, Any]] = None) -> str:
        """记录一轮审查快照"""
        snapshot_id = f"snap_{self._ms_stamp()}"
        snapshot = {
            "snapshot_id": snapshot_id,
            "timestamp": self._now_ts(),
            "action": action,
            "target": target,
            "verdict": verdict,
            "findings_count": len(findings),
            "findings": findings,
            "meta": meta or {},
        }
        self.state["history_snapshots"].append(snapshot)
        self.state["last_action"] = action
        self.state["last_target"] = target
        self.state["last_verdict"] = verdict
        self.state["last_findings"] = findings
        self.save()
        return snapshot_id

    def resolve_pronoun_query(self, user_query: str) -> Dict[str, Any]:
        """消歧代词（如：刚才的、上次的、这套代码、它）并恢复上下文目标"""
        query_lower = user_query.lower()
        resolved_target = None
        reference_type = None

        if any(w in user_query for w in ["刚才的", "上一次", "上次", "上一轮", "刚才那份", "它", "这个文件"]):
            if self.state.get("last_target"):
                resolved_target = self.state["last_target"]
                reference_type = "PRONOUN_RESOLVED"

        if "第二套方案" in user_query or "方案b" in query_lower:
            reference_type = "SCENARIO_SELECTION"
            resolved_target = "稳健基准型 (Standard Production)"

        return {
            "original_query": user_query,
            "has_pronoun_reference": reference_type is not None,
            "reference_type": reference_type,
            "resolved_target": resolved_target or self.state.get("last_target"),
            "context_last_action": self.state.get("last_action"),
            "context_last_verdict": self.state.get("last_verdict"),
        }

    def rollback(self) -> Optional[Dict[str, Any]]:
        """回滚到上一个快照版本"""
        snaps = self.state.get("history_snapshots", [])
        if len(snaps) <= 1:
            return None
        # 弹出当前，恢复上一个
        popped = snaps.pop()
        prev = snaps[-1]
        self.state["last_action"] = prev["action"]
        self.state["last_target"] = prev["target"]
        self.state["last_verdict"] = prev["verdict"]
        self.state["last_findings"] = prev["findings"]
        self.save()
        return prev
