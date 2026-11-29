# -*- coding: utf-8 -*-
"""R02 排队与产能：Kingman 等待时间。"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.methods import business  # noqa: E402

DEPTH = "L3"

NAME = "queue"
DESC = "排队等待：Kingman 近似（利用率/等待/在制品）"

EXAMPLES = [
    "queue --arrivals 12 --service 15",
    "queue --arrivals 12 --service 15 --cv-arrival 1.5 --cv-service 0.8",
]
RETURNS = {
    "ok": "固定 True", "checks": "固定 []（无门禁）",
    "queue": "{utilization, wait_days, cycle_days, wip, note}",
    "next": "固定空串",
}
NOT_FOR = [
    "只做 WIP = 到达率 × 周期的换算 → 用 little",
    "要评估成员/团队负载与超载红线 → 用 capacity check",
    "要做需求波动预测或统计检验 → 交 R06 等执行角色",
]


def add_parser(sp) -> None:
    p = sp.add_parser(NAME, help=DESC)
    p.add_argument("--arrivals", type=float, required=True, help="日均到达")
    p.add_argument("--service", type=float, required=True, help="日均服务能力")
    p.add_argument("--cv-arrival", type=float, default=1.0)
    p.add_argument("--cv-service", type=float, default=1.0)
    p.set_defaults(action=NAME)


def run(args) -> Dict[str, Any]:
    out = business.queue_wait(args.arrivals, args.service, args.cv_arrival, args.cv_service)
    return {"ok": True, "checks": [], "queue": out, "next": ""}
