# -*- coding: utf-8 -*-
"""R02 利特尔法则技能（运营扩展）。"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.methods import core  # noqa: E402

NAME = "little"
DESC = "利特尔法则：WIP = 到达率 × 周期（瓶颈判断）"

EXAMPLES = [
    "little --arrival 4 --cycle 3.5",
]
RETURNS = {
    "ok": "固定 True", "checks": "固定 []（无门禁）",
    "little": "{wip, arrival_rate, cycle_time, note}",
    "next": "固定空串",
}
NOT_FOR = [
    "要看排队等待时间与利用率 → 用 queue（Kingman 近似）",
    "要做完整团队容量负载与派工 → 用 capacity check",
    "要统计显著性或预测建模 → 交 R06 等执行角色",
]


def add_parser(sp) -> None:
    p = sp.add_parser(NAME, help=DESC)
    p.add_argument("--arrival", type=float, required=True, help="件/天")
    p.add_argument("--cycle", type=float, required=True, help="周期（天）")
    p.set_defaults(action=NAME)


def run(args) -> Dict[str, Any]:
    out = core.littles_law(args.arrival, args.cycle)
    return {"ok": True, "checks": [], "little": out, "next": ""}
