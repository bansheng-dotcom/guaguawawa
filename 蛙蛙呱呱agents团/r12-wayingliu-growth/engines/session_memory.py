# -*- coding: utf-8 -*-
"""engines/session_memory.py - L09 会话记忆层（r12 薄适配器）。

增长运营槽位记忆、代词消歧与版本快照回滚。
落盘 / 时间戳 / 快照字典等公共机制由 `shared.engines.session_memory.SlotSnapshotMemory`
承载；本文件只保留原类名 `GrowthSessionMemory`、原方法签名与增长领域消歧规则。
"""
from __future__ import annotations

import copy
import os
import sys
from typing import Any, Dict, List, Optional

_here = os.path.dirname(os.path.abspath(__file__))
_role = os.path.dirname(_here)
_agents = os.path.dirname(_role)
for _p in (_here, _role, _agents):
    if _p not in sys.path:
        sys.path.append(_p)

from shared.engines.session_memory import SlotSnapshotMemory  # noqa: E402


class GrowthSessionMemory(SlotSnapshotMemory):
    """增长运营多轮交互会话记忆池与代词消歧引擎。"""

    ROLE = "r12"
    SESSION_ID = "r12_growth_session"
    DEFAULT_SLOTS = {
        "north_star": "WAU",
        "target_channel": "微信公众号",
        "budget": 50000.0,
        "target_cac": 120.0,
        "k_factor": 1.15,
        "scenario": "steady_lean",
        "audience": "高潜核心付费开发者",
        "extra_slots": {},
    }

    def __init__(self, state_file: Optional[str] = None,
                 session_id: str = "r12_growth_session") -> None:
        super().__init__(state_file, session_id)

    def resolve_pronouns(self, query: str) -> Dict[str, Any]:
        """自然语言代词消歧：解析'按刚才第二套方案'、'切换到小红书渠道'、'把预算换回上一版'等模糊指代。"""
        q = query.lower()
        had_ambiguity = False
        inherited_slots: Dict[str, Any] = {}
        resolved_slots = copy.deepcopy(self.current_state["slots"])

        # 1. 方案/情景消歧
        if any(kw in q for kw in ["刚才", "上一版", "上一个", "刚才那套", "第"]):
            had_ambiguity = True
            if "第二套" in q or "稳健" in q or "steady" in q:
                resolved_slots["scenario"] = "steady_lean"
                inherited_slots["scenario"] = "steady_lean"
            elif "第一套" in q or "极速" in q or "minimal" in q:
                resolved_slots["scenario"] = "minimal_rapid"
                inherited_slots["scenario"] = "minimal_rapid"
            elif "第三套" in q or "全域" in q or "roi" in q or "balanced" in q:
                resolved_slots["scenario"] = "omnichannel_roi_balanced"
                inherited_slots["scenario"] = "omnichannel_roi_balanced"

        # 2. 渠道局部重载
        if "小红书" in q:
            resolved_slots["target_channel"] = "小红书"
            inherited_slots["target_channel"] = "小红书"
        elif "公众号" in q or "微信" in q:
            resolved_slots["target_channel"] = "微信公众号"
            inherited_slots["target_channel"] = "微信公众号"
        elif "信息流" in q or "付费" in q or "投放" in q:
            resolved_slots["target_channel"] = "付费信息流"
            inherited_slots["target_channel"] = "付费信息流"
        elif "aso" in q or "应用商店" in q:
            resolved_slots["target_channel"] = "ASO应用商店"
            inherited_slots["target_channel"] = "ASO应用商店"

        # 3. 北极星指标指代
        if "wau" in q:
            resolved_slots["north_star"] = "WAU"
            inherited_slots["north_star"] = "WAU"
        elif "mau" in q:
            resolved_slots["north_star"] = "MAU"
            inherited_slots["north_star"] = "MAU"
        elif "收入" in q or "arr" in q or "mrr" in q:
            resolved_slots["north_star"] = "MRR"
            inherited_slots["north_star"] = "MRR"

        return {
            "query": query,
            "had_ambiguity": had_ambiguity,
            "inherited_slots": inherited_slots,
            "resolved_slots": resolved_slots,
            "active_north_star": resolved_slots.get("north_star"),
            "active_channel": resolved_slots.get("target_channel"),
            "active_scenario": resolved_slots.get("scenario"),
        }
