# -*- coding: utf-8 -*-
"""R04 verify_loop：7 技能 × 15 动作闭环矩阵。

每个动作：
1. 以子进程真实运行 `python agent.py <skill> <action> ...`（同外部调用方式）；
2. contracts.validate_output：输出必须符合登记契约；
3. review.review_packet（T7 对抗评审）：评审产出本身必须过五检查；
4. result.ok 必须等于该夹具的预期 ok。
全绿退出码 0。
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict, List

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(_HERE), _HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from shared.engines.verify_loop import VerifyLoopCore                # noqa: E402
from skills import _common as c                                     # noqa: E402
import contracts                                                    # noqa: E402
import review as review_lib                                         # noqa: E402

_EXAMPLES = os.path.join(_HERE, "examples")

# (skill, action, 输入夹具, 额外 CLI 参数, 预期 ok)
MATRIX: List[Dict[str, Any]] = [
    {"skill": "artifact", "action": "inventory",
     "input": os.path.join(_EXAMPLES, "artifact_inventory.json"),
     "extra": [], "expect_ok": True},
    {"skill": "artifact", "action": "verify",
     "input": os.path.join(_EXAMPLES, "artifact_verify.json"),
     "extra": [], "expect_ok": True},
    {"skill": "gate", "action": "run",
     "input": os.path.join(_EXAMPLES, "gate_run.json"),
     "extra": [], "expect_ok": True},
    {"skill": "gate", "action": "audit",
     "input": os.path.join(_EXAMPLES, "gate_audit.json"),
     "extra": [], "expect_ok": True},
    {"skill": "criteria", "action": "review",
     "input": os.path.join(_EXAMPLES, "criteria_review.json"),
     "extra": [], "expect_ok": True},
    {"skill": "criteria", "action": "delta",
     "input": os.path.join(_EXAMPLES, "criteria_delta.json"),
     "extra": ["--state", os.path.join(_EXAMPLES, "criteria_delta_state.json")],
     "expect_ok": True},
    {"skill": "quality", "action": "critique",
     "input": os.path.join(_EXAMPLES, "quality_critique.json"),
     "extra": [], "expect_ok": True},
    {"skill": "quality", "action": "converge",
     "input": os.path.join(_EXAMPLES, "quality_converge.json"),
     "extra": ["--compare", os.path.join(_EXAMPLES, "quality_converge_v2.json")],
     "expect_ok": True},
    {"skill": "facts", "action": "check",
     "input": os.path.join(_EXAMPLES, "facts_check.json"),
     "extra": [], "expect_ok": True},
    {"skill": "facts", "action": "trace",
     "input": os.path.join(_EXAMPLES, "facts_trace.json"),
     "extra": ["--text", os.path.join(_EXAMPLES, "facts_trace_source.txt")],
     "expect_ok": True},
    {"skill": "strengths", "action": "mark",
     "input": os.path.join(_EXAMPLES, "strengths_mark.json"),
     "extra": [], "expect_ok": True},
    {"skill": "strengths", "action": "recheck",
     "input": os.path.join(_EXAMPLES, "strengths_recheck.json"),
     "extra": ["--new", os.path.join(_EXAMPLES, "strengths_recheck_new.json")],
     "expect_ok": True},
    {"skill": "human", "action": "package",
     "input": os.path.join(_EXAMPLES, "human_package.json"),
     "extra": [], "expect_ok": True},
    {"skill": "human", "action": "ingest",
     "input": os.path.join(_EXAMPLES, "human_ingest.json"),
     "extra": [], "expect_ok": True},
    {"skill": "human", "action": "ack",
     "input": os.path.join(_EXAMPLES, "human_ack.json"),
     "extra": [], "expect_ok": True},
]


class _RoleVerifyLoop(VerifyLoopCore):
    ROLE = "R04"
    HERE = _HERE
    EX_DIR = _EXAMPLES
    CONTRACTS = contracts
    REVIEW = review_lib
    COMMON = c
    MATRIX = MATRIX


_impl = _RoleVerifyLoop()


def _run_cli(skill: str, action: str, input_path: str, extra: List[str]) -> Dict[str, Any]:
    return _impl.run_cli_envelope(skill, action, input_path, extra)


def run_matrix() -> Dict[str, Any]:
    return _impl.run_envelope()


def _cli() -> int:
    out = run_matrix()
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(_cli())
