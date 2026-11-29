# -*- coding: utf-8 -*-
"""R15 履约仿真：基础固定提前期 或 (s,S)+随机提前期+周期服务水平。"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.methods import advanced, deep  # noqa: E402

NAME = "fulfill-sim"
DESC = "履约仿真：履约率/缺货/库存；可选 (s,S)+随机提前期"

EXAMPLES = [
    "fulfill-sim --demand 100 --sd 20 --lead 5 --capacity 300 --days 60 --sims 500",
    "fulfill-sim --demand 100 --sd 20 --lead 5 --capacity 300 --s 200 --S 600 "
    "--lead-sd 1.5",
]
RETURNS = {
    "ok": "是否成功", "checks": "检查列表（本技能为空）",
    "fulfillment": {
        "method": "fixed_lead 或 sS_random_lead",
        "fill_rate": "履约率（%）", "avg_inventory": "平均库存",
        "avg_stockout_days": "平均缺货天数（fixed_lead）",
        "cycle_service_level": "周期服务水平 %（sS_random_lead）",
        "fill_rate_ci95": "履约率 95% CI（sS_random_lead）",
        "s": "补货点（sS_random_lead）", "S": "补货上限（sS_random_lead）",
        "lead_mean": "提前期均值", "lead_sd": "提前期标准差",
        "warmup_days": "预热天数", "n_sim": "仿真次数（fixed_lead）",
        "days": "仿真天数（fixed_lead）", "note": "假设口径说明",
    },
}
NOT_FOR = [
    "真实订单履约执行与库存变更 → 不在能力内，本技能只做仿真",
    "仿真结果解读与经营决策 → 用 R06 蛙得清",
    "仅需单一安全库存数值 → 用 safety-stock",
]


def add_parser(sp) -> None:
    p = sp.add_parser(NAME, help=DESC)
    p.add_argument("--demand", type=float, required=True)
    p.add_argument("--sd", type=float, required=True)
    p.add_argument("--lead", type=float, required=True)
    p.add_argument("--capacity", type=float, required=True)
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--sims", type=int, default=1000)
    p.add_argument("--lead-sd", type=float, default=0.0, help="提前期标准差；>0 走深度")
    p.add_argument("--s", type=float, default=None, help="补货点")
    p.add_argument("--S", type=float, default=None, help="补货上限")
    p.add_argument("--warmup", type=float, default=0.1, help="预热比例")


def run(args) -> Dict[str, Any]:
    if args.s is not None and args.S is not None:
        out = deep.fulfillment_deep(args.demand, args.sd, args.lead, args.lead_sd,
                                    args.s, args.S, args.days, args.sims, warmup=args.warmup)
        out["method"] = "sS_random_lead"
    else:
        out = advanced.fulfillment_sim(args.demand, args.sd, args.lead, args.capacity,
                                       args.days, args.sims)
        out["method"] = "fixed_lead"
    return {"ok": True, "checks": [], "fulfillment": out}
