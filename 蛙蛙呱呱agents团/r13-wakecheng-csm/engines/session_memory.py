# -*- coding: utf-8 -*-
"""engines/session_memory.py - [L09] 会话记忆层（r13 薄适配器）。

跨轮客户成功会话记忆池、代词消歧与快照回滚。
JSON 落盘 / 时间戳 / 角色路径由 `shared.engines.session_memory.SessionMemoryCore`
承载；本文件保留原类名 `CsmSessionMemory`、原方法签名与 CSM 领域消歧规则。
"""
from __future__ import annotations

import copy
import os
import sys

from core.base.workspace import role_workspace  # noqa: E402

import re
from typing import Any, Dict, Optional

_here = os.path.dirname(os.path.abspath(__file__))
_role = os.path.dirname(_here)
_agents = os.path.dirname(_role)
for _p in (_here, _role, _agents):
    if _p not in sys.path:
        sys.path.append(_p)

from shared.engines.session_memory import SessionMemoryCore  # noqa: E402

_HERE = os.path.dirname(os.path.abspath(__file__))
_PARENT = os.path.dirname(_HERE)
DEFAULT_SESSION_FILE = os.path.join(role_workspace(_PARENT), "session_state.json")


class CsmSessionMemory(SessionMemoryCore):
    """客户成功多轮会话持久化记忆与代词消歧引擎。"""

    ROLE = "r13"

    def __init__(self, state_file: str = DEFAULT_SESSION_FILE):
        self.state_file = state_file
        self.state = self.load()

    def load(self) -> Dict[str, Any]:
        """从磁盘加载会话状态。"""
        return self._read_json_loose(self.state_file, {
            "current_client": "A公司",
            "active_scenario": "steady_standard",
            "recent_clients": ["A公司", "B网络科技", "C制造集团"],
            "slots": {
                "health_score": 82.5,
                "nps": 35.0,
                "risk_level": "LOW",
                "last_selected_scenario": "稳健运营型 (推荐)",
            },
            "history": [],
            "snapshots": [],
        })

    def save(self) -> None:
        """持久化保存会话状态到磁盘。"""
        self._write_json(self.state_file, self.state)

    def resolve_pronouns(self, query: str) -> Dict[str, Any]:
        """对自然语言代词进行消歧解析。"""
        resolved_query = query
        disambiguated = False
        reasons = []

        # 1. 方案代词消歧
        if re.search(r"刚才(?:的)?第[二2]套(?:方案)?|第二套|刚才推荐的方案", query):
            resolved_query = re.sub(
                r"刚才(?:的)?第[二2]套(?:方案)?|第二套|刚才推荐的方案",
                f"【方案：{self.state.get('active_scenario', 'steady_standard')} (稳健运营型)】",
                resolved_query,
            )
            disambiguated = True
            reasons.append("消歧方案代词为当前活跃方案 steady_standard")

        # 2. 客户代词消歧
        if re.search(r"刚才(?:那个)?客户|当前客户|这家公司", query):
            curr_client = self.state.get("current_client", "A公司")
            resolved_query = re.sub(
                r"刚才(?:那个)?客户|当前客户|这家公司",
                f"【客户：{curr_client}】",
                resolved_query,
            )
            disambiguated = True
            reasons.append(f"消歧客户代词为当前客户 {curr_client}")

        return {
            "original_query": query,
            "resolved_query": resolved_query,
            "had_ambiguity": disambiguated,
            "reasons": reasons,
            "active_client": self.state.get("current_client"),
            "active_scenario": self.state.get("active_scenario"),
        }

    def update_context(self, client: Optional[str] = None, scenario: Optional[str] = None, **kwargs) -> None:
        """更新会话上下文槽位。"""
        if client:
            self.state["current_client"] = client
            if client not in self.state.get("recent_clients", []):
                self.state.setdefault("recent_clients", []).insert(0, client)
        if scenario:
            self.state["active_scenario"] = scenario

        for k, v in kwargs.items():
            self.state.setdefault("slots", {})[k] = v

        self.save()

    def create_snapshot(self, label: str = "manual_snapshot") -> str:
        """创建当前记忆快照。"""
        snap_id = f"snap_{self._stamp('%Y%m%d_%H%M%S')}"
        snapshot = {
            "snapshot_id": snap_id,
            "label": label,
            "created_at": self._iso_now(),
            "data": copy.deepcopy({
                "current_client": self.state.get("current_client"),
                "active_scenario": self.state.get("active_scenario"),
                "slots": self.state.get("slots", {}),
            }),
        }
        self.state.setdefault("snapshots", []).append(snapshot)
        self.save()
        return snap_id

    def rollback(self, snapshot_id: str) -> bool:
        """根据快照 ID 一键回滚会话状态。"""
        snaps = self.state.get("snapshots", [])
        for s in snaps:
            if s.get("snapshot_id") == snapshot_id:
                data = copy.deepcopy(s.get("data", {}))
                self.state["current_client"] = data.get("current_client")
                self.state["active_scenario"] = data.get("active_scenario")
                self.state["slots"] = data.get("slots", {})
                self.save()
                return True
        return False
