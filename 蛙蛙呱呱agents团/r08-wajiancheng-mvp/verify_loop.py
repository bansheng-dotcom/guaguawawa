# -*- coding: utf-8 -*-
"""R08 verify_loop：14动作闭环矩阵（契约 × 执行 × 结构 × 评审门 四门全绿）。

每行四步验证：
1. 子进程真实运行 python agent.py <skill> <action> --input <examples 夹具>
2. contracts.validate_input + validate_output —— 契约双向校验（干净行硬门禁；
   脏行输入语义坏、允许契约放行，但输出结构必须仍合规）
3. review.review_packet —— T7 对抗评审（干净产出必须过评审；脏产出无矛盾也过）
4. ok 语义 —— result.ok == expect_ok 且 exit code 与 expect_ok 一致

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

# 行结构：{skill, action, input, expect_ok, full_check}
# full_check=True：契约双向校验 + 对抗评审都作为硬门禁
_CLEAN_ROWS = [
    ("slice", "slice", "slice.json"),
    ("slice", "mvp", "mvp.json"),
    ("scaffold", "scaffold", "scaffold.json"),
    ("scaffold", "spec", "spec.json"),
    ("landing", "landing", "landing.json"),
    ("landing", "form", "form.json"),
    ("saas", "saas", "saas.json"),
    ("saas", "email", "email.json"),
    ("prototype", "prototype", "prototype.json"),
    ("prototype", "screen", "screen.json"),
    ("design", "design", "design.json"),
    ("design", "token", "token.json"),
    ("qa", "qa", "qa.json"),
    ("qa", "handoff", "handoff.json"),
]
_DIRTY_ROWS = [
    ("slice", "slice", "slice_dirty.json"),
    ("slice", "mvp", "mvp_dirty.json"),
    ("scaffold", "scaffold", "scaffold_dirty.json"),
    ("scaffold", "spec", "spec_dirty.json"),
    ("landing", "landing", "landing_dirty.json"),
    ("landing", "form", "form_dirty.json"),
    ("saas", "saas", "saas_dirty.json"),
    ("saas", "email", "email_dirty.json"),
    ("prototype", "prototype", "prototype_dirty.json"),
    ("prototype", "screen", "screen_dirty.json"),
    ("design", "design", "design_dirty.json"),
    ("design", "token", "token_dirty.json"),
    ("qa", "qa", "qa_dirty.json"),
    ("qa", "handoff", "handoff_dirty.json"),
]


class _RoleVerifyLoop(VerifyLoopCore):
    ROLE = "R08"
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
