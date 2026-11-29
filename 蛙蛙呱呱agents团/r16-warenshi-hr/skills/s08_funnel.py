# -*- coding: utf-8 -*-
"""R16 招聘漏斗：逐级转化率与瓶颈。"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.methods import business  # noqa: E402

DEPTH = "L3"

NAME = "funnel"
DESC = "招聘漏斗：投递→筛选→面试→Offer→入职转化与瓶颈"

EXAMPLES = [
    "funnel --applied 120 --screened 60 --interviewed 24 --offers 8 --hires 6",
]
RETURNS = {
    "ok": "是否计算成功",
    "checks": "空列表（本技能不产出逐条门禁）",
    "funnel": {
        "conversion_pct": "逐级转化率（%），分母为 0 时为 null",
        "overall_pct": "整体投递→入职转化率（%）",
        "bottleneck": "转化率最低的环节名",
        "hires_per_100_applicants": "每 100 名投递的入职数",
        "note": "口径说明",
    },
}
NOT_FOR = [
    "瓶颈的归因、招聘周期与成本判断 → 归 r06（funnel 只算转化率）",
    "招聘合规与录用决策 → 归 r03 / R01",
    "多层转化率的显著性与置信区间 → 用 r06 的 ttest/anova",
]


def add_parser(sp) -> None:
    p = sp.add_parser(NAME, help=DESC)
    p.add_argument("--applied", type=float, required=True)
    p.add_argument("--screened", type=float, required=True)
    p.add_argument("--interviewed", type=float, required=True)
    p.add_argument("--offers", type=float, required=True)
    p.add_argument("--hires", type=float, required=True)


def run(args) -> Dict[str, Any]:
    out = business.hiring_funnel(args.applied, args.screened, args.interviewed,
                                 args.offers, args.hires)
    return {"ok": True, "checks": [], "funnel": out}
