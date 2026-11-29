# -*- coding: utf-8 -*-
"""engines/session_memory.py - [L09] 会话记忆层（r17 薄适配器）。

自动化多轮会话状态池、代词消歧与快照回退。
存储路径 / JSON 落盘 / 快照链 / 时间戳由
`shared.engines.session_memory.ContextSnapshotStore` 承载；本文件保留原类名
`AutomationSessionMemory`（及别名 `SessionMemory`）、原方法签名与自动化领域消歧规则。
"""
from __future__ import annotations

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

from shared.engines.session_memory import ContextSnapshotStore  # noqa: E402

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_WS = os.path.join(role_workspace(_HERE))
SESSION_FILE = os.path.join(_WS, "session_state.json")


class AutomationSessionMemory(ContextSnapshotStore):
    """自动化多轮会话记忆池与代词消歧引擎。"""

    ROLE = "r17"
    ROLLBACK_PICK = "previous"
    FALLBACK_STATE = {"snapshots": [], "slots": {}}

    def __init__(self, storage_path: str = SESSION_FILE):
        super().__init__(storage_path)

    def _initial_state(self) -> Dict[str, Any]:
        return {
            "session_id": "r17_default_session",
            "last_active": self._iso_now(),
            "current_context": {},
            "last_workflow_id": None,
            "last_scenario_selected": None,
            "slots": {},
            "snapshots": [],
        }

    def disambiguate_query(self, query: str) -> Dict[str, Any]:
        """对自然语言中的指示代词进行上下文消歧与槽位解析。"""
        state = self.load_state()
        ctx = state.get("current_context", {})
        slots = state.get("slots", {})

        resolved = {"original_query": query, "resolved": True, "params": {}}

        # 代词消歧规则 1: "第N套方案" -> 从上下文场景中提取
        sc_match = re.search(r"第([一二三123])套方案", query)
        if sc_match:
            idx_map = {"一": 0, "1": 0, "二": 1, "2": 1, "三": 2, "3": 2}
            target_idx = idx_map[sc_match.group(1)]
            scenarios = ctx.get("scenarios") or [
                {"name": "极速轻量同步版"}, {"name": "稳健队列缓冲版"}, {"name": "企业分布式编排版"}
            ]
            if 0 <= target_idx < len(scenarios):
                resolved["params"]["selected_scenario"] = scenarios[target_idx]
                slots["selected_scenario"] = scenarios[target_idx]

        # 代词消歧规则 2: "把重试次数改成N次"
        retry_match = re.search(r"重试\s*(\d+)\s*次", query)
        if retry_match:
            resolved["params"]["max_retries"] = int(retry_match.group(1))
            slots["max_retries"] = int(retry_match.group(1))

        # 代词消歧规则 3: "回滚/撤销"
        if "回滚" in query or "撤回" in query or "恢复上个版本" in query:
            rb_data = self.rollback()
            resolved["params"]["rollback_executed"] = True
            resolved["params"]["restored_data"] = rb_data

        state["slots"] = slots
        self.save_state(state)
        return resolved


# 别名兼容
SessionMemory = AutomationSessionMemory
