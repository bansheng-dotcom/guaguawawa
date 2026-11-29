# -*- coding: utf-8 -*-
"""R17 重试可靠性：最终成功率 / 期望尝试次数。"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.methods import business  # noqa: E402

DEPTH = "L3"

NAME = "retry-model"
DESC = "重试可靠性模型（retry-model）：最终成功率/期望尝试/失败概率"

EXAMPLES = [
    "retry-model --success-prob 0.8 --max-attempts 3",
]
RETURNS = {
    "ok": "恒为 True（计算型技能不做门禁）",
    "checks": "空列表",
    "retry_model": {
        "eventual_success_pct": "最终成功率（%）",
        "expected_attempts": "期望尝试次数",
        "failure_pct": "最终失败率（%）",
        "note": "假设与提醒（独立同分布/非幂等放大副作用）",
    },
}
NOT_FOR = [
    "重试策略结构校验（幂等/死信/超时）→ retry",
    "真实执行重试或故障恢复 → blocked；可靠性恢复归 r20 蛙值守",
    "成功率参数的业务取值拍板 → 归对应业务角色",
]


def add_parser(sp) -> None:
    p = sp.add_parser(NAME, help=DESC)
    p.add_argument("--success-prob", type=float, required=True)
    p.add_argument("--max-attempts", type=int, required=True)


def run(args) -> Dict[str, Any]:
    out = business.retry_reliability(args.success_prob, args.max_attempts)
    return {"ok": True, "checks": [], "retry_model": out}
