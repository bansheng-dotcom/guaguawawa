# -*- coding: utf-8 -*-
"""engines/session_memory.py - [L09] 会话记忆层（r15 薄适配器）。

供应链多轮会话状态池、代词消歧与快照回退。
存储路径 / JSON 落盘 / 快照链 / 时间戳由
`shared.engines.session_memory.ContextSnapshotStore` 承载；本文件保留原类名
`ERPSessionMemory`、原方法签名与供应链领域消歧规则。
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


class ERPSessionMemory(ContextSnapshotStore):
    """ERP 多轮会话记忆池与代词消歧引擎。"""

    ROLE = "r15"

    def __init__(self, storage_path: str = SESSION_FILE):
        super().__init__(storage_path)

    def _initial_state(self) -> Dict[str, Any]:
        return {
            "session_id": "r15_default_session",
            "last_active": self._iso_now(),
            "current_context": {},
            "last_order": None,
            "last_scenario_selected": None,
            "snapshots": [],
        }

    def disambiguate_query(self, query: str) -> Dict[str, Any]:
        """对自然语言代词进行消歧解析。"""
        state = self.load_state()
        ctx = state.get("current_context", {})
        resolved = {"original_query": query, "disambiguated": query, "referenced_context": {}}

        # 1. 匹配“按刚才第二套方案 / 方案B”
        if re.search(r"(?:刚才|上次|第[二2]套|方案[B2]|第二种|推荐方案)", query):
            resolved["disambiguated"] = query + " [消歧映射：选用 SCN_B_EOQ 稳健经济批量方案]"
            resolved["referenced_context"]["selected_scenario"] = "SCN_B_EOQ"
            state["last_scenario_selected"] = "SCN_B_EOQ"

        # 2. 匹配“把刚才那个订单追加 / 增加”
        add_match = re.search(r"(?:追加|增加|加点)\s*(\d+)\s*(?:件|个)?", query)
        if add_match and ctx.get("item_code"):
            add_qty = float(add_match.group(1))
            resolved["disambiguated"] = query + f" [消歧映射：对物料 {ctx.get('item_code')} 追加数量 {add_qty}]"
            resolved["referenced_context"]["item_code"] = ctx.get("item_code")
            resolved["referenced_context"]["added_qty"] = add_qty

        # 3. 匹配“刚才那笔采购”
        if "刚才" in query or "上次" in query:
            if "last_order_id" in ctx:
                resolved["referenced_context"]["order_id"] = ctx["last_order_id"]

        self.save_state(state)
        return resolved
