# -*- coding: utf-8 -*-
"""R01 决策期望值：EV + 盈亏平衡概率 + 敏感性。"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict

from . import _common as c

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.methods import business  # noqa: E402

DEPTH = "L3"

NAME = "ev"
DESC = "决策期望值：EV 排序 + 盈亏平衡 p + 敏感性"

EXAMPLES = [
    "ev --input artifacts/r01_ev.json",
]
RETURNS = {
    "ok": "是否成功计算（缺 options 时为 False）",
    "checks": "恒为空列表（本技能无逐条门禁）",
    "ev": "ranking[{name,ev,p}] / best / breakeven_p_vs_second / sensitivity / note",
    "error": "仅失败时出现，如「缺 options」",
}
NOT_FOR = [
    "需要可逆性与决策卡门禁 → 用 decide；EV 只是排序工具，不判该不该做",
    "概率来源没交代、只想让工具替你证明结论 → 不适用；p 必须自带来源",
    "多变量不确定性建模/蒙特卡洛 → 走 r06 的分析方法库，不在这里硬算",
]


def add_parser(sp) -> None:
    p = sp.add_parser(NAME, help=DESC)
    p.add_argument("--input", required=True, help="JSON，含 options[]")


def run(args) -> Dict[str, Any]:
    data = c.load_json(args.input)
    options = data.get("options", data if isinstance(data, list) else [])
    if not options:
        return {"ok": False, "checks": [], "error": "缺 options"}
    return {"ok": True, "checks": [], "ev": business.expected_value(options)}
