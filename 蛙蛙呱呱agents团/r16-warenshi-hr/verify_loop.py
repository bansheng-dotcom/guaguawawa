# -*- coding: utf-8 -*-
"""R16 verify_loop：16 动作闭环矩阵（契约 × 执行 × 结构 × 评审门 四门全绿）。

每行四步验证：
1. 子进程真实运行 python agent.py <skill> <action> --input <examples 夹具>
2. contracts.validate_input + validate_output —— 契约双向校验（干净行硬门禁；
   脏行输入语义坏、允许契约放行，但输出结构必须仍合规）
3. review.review_packet —— T7 对抗评审（干净产出必须过评审）
4. ok 语义 —— result.ok == expect_ok 且 exit code 与 expect_ok 一致

共 32 行 = 16 干净 + 16 脏数据。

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

# Windows 中文控制台默认 GBK（R07 踩坑）；矩阵行虽用 ASCII 标记，但 notes 含中文。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass

import contracts                                                      # noqa: E402
import review as review_lib                                          # noqa: E402
from shared.engines.verify_loop import VerifyLoopCore                # noqa: E402

EX = os.path.join(_HERE, "examples")

# 行结构：(skill, action, 夹具文件名)
_CLEAN_ROWS = [
    ("recruit", "opening", "opening.json"),
    ("recruit", "applicant", "applicant.json"),
    ("recruit", "offer", "offer.json"),
    ("people", "employee", "employee.json"),
    ("people", "profile", "profile.json"),
    ("people", "contract", "contract.json"),
    ("attendance", "attendance", "attendance.json"),
    ("attendance", "leave", "leave.json"),
    ("performance", "appraisal", "appraisal.json"),
    ("performance", "goal", "goal.json"),
    ("payroll", "input", "payroll_input.json"),
    ("payroll", "calc", "payroll_calc.json"),
    ("expense", "claim", "claim.json"),
    ("expense", "benefit", "benefit.json"),
    ("report", "headcount", "headcount.json"),
    ("report", "report", "report.json"),
]
_DIRTY_ROWS = [
    ("recruit", "opening", "opening_dirty.json"),
    ("recruit", "applicant", "applicant_dirty.json"),
    ("recruit", "offer", "offer_dirty.json"),
    ("people", "employee", "employee_dirty.json"),
    ("people", "profile", "profile_dirty.json"),
    ("people", "contract", "contract_dirty.json"),
    ("attendance", "attendance", "attendance_dirty.json"),
    ("attendance", "leave", "leave_dirty.json"),
    ("performance", "appraisal", "appraisal_dirty.json"),
    ("performance", "goal", "goal_dirty.json"),
    ("payroll", "input", "payroll_input_dirty.json"),
    ("payroll", "calc", "payroll_calc_dirty.json"),
    ("expense", "claim", "claim_dirty.json"),
    ("expense", "benefit", "benefit_dirty.json"),
    ("report", "headcount", "headcount_dirty.json"),
    ("report", "report", "report_dirty.json"),
]


class _RoleVerifyLoop(VerifyLoopCore):
    ROLE = "R16"
    HERE = _HERE
    EX_DIR = EX
    CONTRACTS = contracts
    REVIEW = review_lib
    CLEAN_ROWS = _CLEAN_ROWS
    DIRTY_ROWS = _DIRTY_ROWS
    HAS_EXTRA = False
    ENV_UTF8 = True
    PARSE_TOLERANT = True
    REVIEW_MODE = "ok"
    REVIEW_ROUTE = True
    ROW_VERDICT = True
    SKILL_WIDTH = 24
    INPUT_WIDTH = 28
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
