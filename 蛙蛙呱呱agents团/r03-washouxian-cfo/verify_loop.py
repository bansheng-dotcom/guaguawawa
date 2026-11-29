# -*- coding: utf-8 -*-
"""R03 蛙守线 verify_loop：逐动作「跑到绿」循环。

对 24 个动作各执行一轮：夹具 → 契约校验 → CLI 执行 → 结构校验 →
评审门（输出可评审化）。任何一步红即报 FAIL 并继续，最后汇总。
可独立运行：python verify_loop.py
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.dirname(HERE))

from shared.engines.verify_loop import VerifyLoopCore  # noqa: E402
from skills import _common as c  # noqa: E402
import contracts  # noqa: E402

TOOL = os.path.join(HERE, "agent.py")
EX = os.path.join(HERE, "examples")
RESULT_MARK = "__AGENT_RESULT__ "

ACTIONS = [
    ("financial", "rollforward"), ("financial", "recon"),
    ("financial", "variance"),
    ("cfo", "runway"), ("cfo", "unitecon"), ("cfo", "healthcheck"),
    ("tax", "iso"), ("tax", "rmd"), ("tax", "safeharbor"),
    ("contract", "scan"), ("contract", "policy"), ("contract", "redline"),
    ("privacy", "map"), ("privacy", "dsr"), ("privacy", "minimize"),
    ("aigov", "frameworks"), ("aigov", "aiclassify"),
    ("aigov", "disclose"),
    ("audit", "retention"), ("audit", "mockaudit"), ("audit", "evidence"),
    ("risk", "kyc"), ("risk", "aml"), ("risk", "adreview"),
]


class _RoleVerifyLoop(VerifyLoopCore):
    ROLE = "R03"
    HERE = HERE
    EX_DIR = EX
    CONTRACTS = contracts
    COMMON = c
    ACTIONS = ACTIONS
    TOOL = TOOL
    RESULT_MARK = RESULT_MARK
    TIMEOUT = 120
    MAX_ROUNDS = 3


_impl = _RoleVerifyLoop()


def _cli(skill, action, input_path):
    return _impl.cli_step(skill, action, input_path)


def verify_once(skill: str, action: str) -> tuple:
    return _impl.verify_once(skill, action)


def run_loop(max_rounds: int = 3) -> bool:
    return _impl.run_loop(max_rounds)


if __name__ == "__main__":
    sys.exit(0 if run_loop() else 1)
