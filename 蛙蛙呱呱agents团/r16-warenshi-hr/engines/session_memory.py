# -*- coding: utf-8 -*-
"""engines/session_memory.py - [L09] 会话记忆层（r16 薄适配器）。

人事多轮会话状态池、代词消歧与快照回退。
存储路径 / JSON 落盘 / 快照链 / 时间戳由
`shared.engines.session_memory.ContextSnapshotStore` 承载；本文件保留原类名
`HRSessionMemory`（及别名 `SessionMemory`）、原方法签名与人事领域消歧规则。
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


class HRSessionMemory(ContextSnapshotStore):
    """HR 多轮会话记忆池与代词消歧引擎。"""

    ROLE = "r16"

    def __init__(self, storage_path: str = SESSION_FILE):
        super().__init__(storage_path)

    def _initial_state(self) -> Dict[str, Any]:
        return {
            "session_id": "r16_default_session",
            "last_active": self._iso_now(),
            "current_context": {},
            "last_employee_id": None,
            "last_scenario_selected": None,
            "snapshots": [],
        }

    def disambiguate_query(self, query: str) -> Dict[str, Any]:
        """对自然语言代词进行消歧解析。"""
        state = self.load_state()
        ctx = state.get("current_context", {})
        resolved = {"original_query": query, "disambiguated": query, "referenced_context": {}}

        # 1. 匹配“按刚才第二套方案招人 / 方案B”
        if re.search(r"(?:刚才|上次|第[二2]套|方案[B2]|第二种|推荐方案)", query):
            resolved["disambiguated"] = query + " [消歧映射：选用 SCN_B 均衡稳健招聘方案]"
            resolved["referenced_context"]["selected_scenario"] = "SCN_B"
            state["last_scenario_selected"] = "SCN_B"

        # 2. 匹配“把上次那个前端岗薪酬上限调高2k / 追加 / 增加”
        sal_match = re.search(r"(?:调高|增加|上浮)\s*(\d+)(?:k|元|K)?", query)
        if sal_match:
            inc_val = float(sal_match.group(1)) * (1000 if "k" in query.lower() else 1)
            role_target = ctx.get("role_name", "目标岗位")
            resolved["disambiguated"] = query + f" [消歧映射：对岗位 {role_target} 薪酬上限上调 {inc_val} 元]"
            resolved["referenced_context"]["role_name"] = role_target
            resolved["referenced_context"]["salary_increment"] = inc_val

        # 3. 匹配“回滚到上一版考勤账 / 上次”
        if "回滚" in query or "上一版" in query:
            resolved["referenced_context"]["action"] = "ROLLBACK"
            if snaps := state.get("snapshots", []):
                resolved["referenced_context"]["target_snapshot"] = snaps[-1]["snapshot_id"]

        # 4. 匹配“上次那个员工”
        if "刚才" in query or "上次" in query:
            if "employee_id" in ctx:
                resolved["referenced_context"]["employee_id"] = ctx["employee_id"]

        self.save_state(state)
        return resolved


# 别名
SessionMemory = HRSessionMemory
