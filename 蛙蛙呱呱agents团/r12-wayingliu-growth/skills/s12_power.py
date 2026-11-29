# -*- coding: utf-8 -*-
"""R12 实验功效：两比例样本量 / MDE。"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.methods import business  # noqa: E402

DEPTH = "L3"

NAME = "power"
DESC = "实验功效：两比例样本量（baseline/MDE/alpha/power）"

EXAMPLES = [
    "power --baseline 0.1 --mde 0.02 --alpha 0.05 --power 0.8",
]
RETURNS = {
    "ok": "恒为 true", "checks": "空列表",
    "power": {
        "n_per_group": "每组样本量", "n_total": "两组总样本量",
        "baseline": "基线转化率", "mde": "最小可检测提升",
        "alpha": "显著性水平", "power": "统计功效", "note": "口径说明",
    },
}
NOT_FOR = [
    "连续指标的样本量估算 → 交 r06 分析",
    "实验方案设计与分流实施 → 用 growth_chain experiment 或归 r07 产品",
    "实验结果的显著性判定不在本技能范围",
]


def add_parser(sp) -> None:
    p = sp.add_parser(NAME, help=DESC)
    p.add_argument("--baseline", type=float, required=True)
    p.add_argument("--mde", type=float, required=True)
    p.add_argument("--alpha", type=float, default=0.05)
    p.add_argument("--power", type=float, default=0.8)


def run(args) -> Dict[str, Any]:
    out = business.experiment_power(args.baseline, args.mde, args.alpha, args.power)
    return {"ok": True, "checks": [], "power": out}
