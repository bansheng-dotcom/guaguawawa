# -*- coding: utf-8 -*-
"""engines/session_memory.py - L09 会话记忆层（r11 薄适配器）。

持久化会话状态、创作槽位记忆、代词消歧与版本快照回滚。
落盘 / 时间戳 / 快照字典等公共机制由 `shared.engines.session_memory.SlotSnapshotMemory`
承载；本文件只保留原类名 `ContentSessionMemory`、原方法签名与文案领域消歧规则。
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


class ContentSessionMemory(SlotSnapshotMemory):
    """文案创作与运营会话记忆池。"""

    ROLE = "r11"
    SESSION_ID = "r11_default_session"
    DEFAULT_SLOTS = {
        "topic": "内容复利与自动化运营",
        "channel": "微信公众号",
        "style": "深度硬核",
        "title": "默认长文标题",
        "target_audience": "研发与业务负责人",
        "extra_slots": {},
    }

    def __init__(self, state_file: Optional[str] = None,
                 session_id: str = "r11_default_session") -> None:
        super().__init__(state_file, session_id)

    def resolve_pronouns(self, query: str) -> Dict[str, Any]:
        """自然语言代词消歧：解析'按刚才第二套风格'、'换成小红书渠道'、'把刚才的标题换掉'等模糊指代。"""
        q = query.lower()
        had_ambiguity = False
        inherited_slots: Dict[str, Any] = {}
        resolved_slots = copy.deepcopy(self.current_state["slots"])

        # 1. 样式/方案消歧
        if any(kw in q for kw in ["刚才", "上一版", "上一个", "刚才那套"]):
            had_ambiguity = True
            if "第二套" in q or "情感" in q or "故事" in q:
                resolved_slots["style"] = "故事共鸣流"
                inherited_slots["style"] = "故事共鸣流"
            elif "第一套" in q or "极简" in q or "数据" in q:
                resolved_slots["style"] = "极简数据流"
                inherited_slots["style"] = "极简数据流"
            elif "第三套" in q or "爆款" in q or "转化" in q:
                resolved_slots["style"] = "爆款转化流"
                inherited_slots["style"] = "爆款转化流"

        # 2. 渠道局部重载
        if "小红书" in q:
            resolved_slots["channel"] = "小红书笔记"
            inherited_slots["channel"] = "小红书笔记"
        elif "公众号" in q or "微信" in q:
            resolved_slots["channel"] = "微信公众号"
            inherited_slots["channel"] = "微信公众号"
        elif "知乎" in q:
            resolved_slots["channel"] = "知乎专栏/回答"
            inherited_slots["channel"] = "知乎专栏/回答"

        return {
            "query": query,
            "had_ambiguity": had_ambiguity,
            "inherited_slots": inherited_slots,
            "resolved_slots": resolved_slots,
            "active_topic": resolved_slots.get("topic"),
            "active_channel": resolved_slots.get("channel"),
            "active_style": resolved_slots.get("style"),
        }
