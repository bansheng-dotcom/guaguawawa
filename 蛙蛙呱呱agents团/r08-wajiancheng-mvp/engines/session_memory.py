# -*- coding: utf-8 -*-
"""engines/session_memory.py - L09 会话记忆层（r08 薄适配器）。

多轮原型会话记忆、代词消歧与原型快照回滚。
JSON 落盘 / 时间戳 / 角色路径由 `shared.engines.session_memory.SessionMemoryCore`
承载；本文件保留原类名 `PrototypeSessionMemory`、原方法签名与原型领域消歧规则。
"""
from __future__ import annotations

import copy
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


class PrototypeSessionMemory(SessionMemoryCore):
    """R08 L09 多轮原型会话记忆与代词消歧引擎。"""

    ROLE = "r08"

    def __init__(self, state_file: Optional[str] = None):
        if state_file is None:
            state_file = os.path.join(
                role_workspace(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                "session_state.json",
            )
        self.state_file = state_file
        self.state = self._load()

    def _load(self) -> Dict[str, Any]:
        return self._read_json_loose(self.state_file, {
            "current_context": {},
            "recent_scenarios": [],
            "snapshots": [],
            "updated_at": self._now_ts(),
        })

    def _save(self) -> None:
        self.state["updated_at"] = self._now_ts()
        self._write_json(self.state_file, self.state)

    def save_snapshot(self, version_tag: str, artifact_data: Dict[str, Any]) -> str:
        """保存历史原型快照。"""
        snap = {
            "version": version_tag,
            "timestamp": self._now_ts(),
            "data": copy.deepcopy(artifact_data),
        }
        self.state["snapshots"].append(snap)
        self.state["current_context"] = copy.deepcopy(artifact_data)
        self._save()
        return version_tag

    def rollback_to(self, version_tag: str) -> Optional[Dict[str, Any]]:
        """按版本标签一键回滚历史原型快照。"""
        for snap in reversed(self.state["snapshots"]):
            if snap["version"] == version_tag:
                self.state["current_context"] = copy.deepcopy(snap["data"])
                self._save()
                return snap["data"]
        return None

    def resolve_pronouns(self, query: str) -> Dict[str, Any]:
        """对包含代词的自然语言指令进行意图与上下文消歧。"""
        had_ambiguity = False
        resolved_context = {}
        disambiguated_query = query

        pronouns = ["刚才的", "上一个", "刚才第二套", "上一版", "原先的", "那个方案"]
        if any(p in query for p in pronouns):
            had_ambiguity = True
            if self.state.get("current_context"):
                resolved_context = self.state["current_context"]
                disambiguated_query = f"基于上下文已锁定实体: {query}"

        return {
            "had_ambiguity": had_ambiguity,
            "original_query": query,
            "disambiguated_query": disambiguated_query,
            "bound_context": resolved_context,
            "snapshot_count": len(self.state.get("snapshots", [])),
        }
