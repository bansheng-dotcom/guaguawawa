# -*- coding: utf-8 -*-
"""R13 verify_loop：16 动作闭环矩阵（契约 × 执行 × 结构 × 评审门 四门全绿）。

每行四步验证：
1. 子进程真实运行 python agent.py <skill> <action> --input <examples 夹具>
2. contracts.validate_input + validate_output —— 契约双向校验（干净行硬门禁；
   脏行输入语义坏、允许契约放行，但输出结构必须仍合规）
3. review.review_packet —— T7 对抗评审（干净产出必须过评审）
4. ok 语义 —— result.ok == expect_ok 且 exit code 与 expect_ok 一致

注：probe 动作（automation）无输入夹具、恒 ok=true（如实降级），不在本矩阵内，
由 run_tests.py 单独断言。

运行：python verify_loop.py
"""
from __future__ import annotations

import os
import sys
from typing import Any, Dict, List

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
for _p in (_ROOT, _HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import contracts                                                      # noqa: E402
import review as review_lib                                          # noqa: E402
from shared.engines.verify_loop import VerifyLoopCore                # noqa: E402

EX = os.path.join(_HERE, "examples")

# 行结构：(skill, action, 夹具后缀)
_CLEAN_ROWS = [
    ("crm", "person", "person.json"),
    ("crm", "company", "company.json"),
    ("pipeline", "pipeline", "pipeline.json"),
    ("pipeline", "opp", "opp.json"),
    ("activity", "activity", "activity.json"),
    ("activity", "log", "log.json"),
    ("support", "inbox", "inbox.json"),
    ("support", "ticket", "ticket.json"),
    ("voc", "survey", "survey.json"),
    ("voc", "voc", "voc.json"),
    ("health", "health", "health.json"),
    ("health", "risk", "risk.json"),
    ("knowledge", "faq", "faq.json"),
    ("knowledge", "escalation", "escalation.json"),
    ("automation", "automation", "automation.json"),
]
_DIRTY_ROWS = [
    ("crm", "person", "person_dirty.json"),
    ("crm", "company", "company_dirty.json"),
    ("pipeline", "pipeline", "pipeline_dirty.json"),
    ("pipeline", "opp", "opp_dirty.json"),
    ("activity", "activity", "activity_dirty.json"),
    ("activity", "log", "log_dirty.json"),
    ("support", "inbox", "inbox_dirty.json"),
    ("support", "ticket", "ticket_dirty.json"),
    ("voc", "survey", "survey_dirty.json"),
    ("voc", "voc", "voc_dirty.json"),
    ("health", "health", "health_dirty.json"),
    ("health", "risk", "risk_dirty.json"),
    ("knowledge", "faq", "faq_dirty.json"),
    ("knowledge", "escalation", "escalation_dirty.json"),
    ("automation", "automation", "automation_dirty.json"),
]


class _RoleVerifyLoop(VerifyLoopCore):
    ROLE = "R13"
    HERE = _HERE
    EX_DIR = EX
    CONTRACTS = contracts
    REVIEW = review_lib
    CLEAN_ROWS = _CLEAN_ROWS
    DIRTY_ROWS = _DIRTY_ROWS
    HAS_EXTRA = False
    ENV_UTF8 = False
    PARSE_TOLERANT = True
    REVIEW_MODE = "ok"
    REVIEW_ROUTE = True
    ROW_VERDICT = True
    SKILL_WIDTH = 22
    INPUT_WIDTH = 24
    CLI_FIELD = "verdict"
    TIMEOUT = 60


_impl = _RoleVerifyLoop()
MATRIX: List[Dict[str, Any]] = _impl.build_matrix()
_RoleVerifyLoop.MATRIX = MATRIX


def _run_subprocess(skill: str, action: str, input_path: str):
    return _impl.run_subprocess_step(skill, action, input_path)


def run_all() -> Dict[str, Any]:
    return _impl.run_matrix()


def _cli() -> int:
    return _impl.cli_matrix()


if __name__ == "__main__":
    raise SystemExit(_cli())
