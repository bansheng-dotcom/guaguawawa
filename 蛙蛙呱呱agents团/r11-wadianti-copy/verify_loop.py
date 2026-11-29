# -*- coding: utf-8 -*-
"""R11 verify_loop：16 动作闭环矩阵（契约 × 执行 × 结构 × 评审门 四门全绿）。

每行四步验证：
1. 子进程真实运行 python agent.py <skill> <action> --input <examples 夹具>
2. contracts.validate_input + validate_output —— 契约双向校验（干净行硬门禁；
   脏行输入语义坏、允许契约放行，但输出结构必须仍合规）
3. review.review_packet —— T7 对抗评审（干净产出必须过评审）
4. ok 语义 —— result.ok == expect_ok 且 exit code 与 expect_ok 一致

注：probe 动作（localize）无输入夹具、恒 ok=true（如实降级），不在本矩阵内，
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

# 行结构：{skill, action, input, expect_ok, full_check}
# full_check=True：契约双向校验 + 对抗评审都作为硬门禁
_CLEAN_ROWS = [
    ("topic", "brief", "brief.json"),
    ("topic", "plan", "plan.json"),
    ("seo", "keyword", "keyword.json"),
    ("seo", "audit", "audit.json"),
    ("hook", "hook", "hook.json"),
    ("hook", "outline", "outline.json"),
    ("copy", "article", "article.json"),
    ("copy", "script", "script.json"),
    ("voice", "guide", "guide.json"),
    ("voice", "edit", "edit.json"),
    ("pr", "ad", "ad.json"),
    ("pr", "press", "press.json"),
    ("platform", "adapt", "adapt.json"),
    ("platform", "publish", "publish.json"),
    ("localize", "term", "term.json"),
    ("localize", "review", "review_localize.json"),
]
_DIRTY_ROWS = [
    ("topic", "brief", "brief_dirty.json"),
    ("topic", "plan", "plan_dirty.json"),
    ("seo", "keyword", "keyword_dirty.json"),
    ("seo", "audit", "audit_dirty.json"),
    ("hook", "hook", "hook_dirty.json"),
    ("hook", "outline", "outline_dirty.json"),
    ("copy", "article", "article_dirty.json"),
    ("copy", "script", "script_dirty.json"),
    ("voice", "guide", "guide_dirty.json"),
    ("voice", "edit", "edit_dirty.json"),
    ("pr", "ad", "ad_dirty.json"),
    ("pr", "press", "press_dirty.json"),
    ("platform", "adapt", "adapt_dirty.json"),
    ("platform", "publish", "publish_dirty.json"),
    ("localize", "term", "term_dirty.json"),
    ("localize", "review", "review_localize_dirty.json"),
]


class _RoleVerifyLoop(VerifyLoopCore):
    ROLE = "R11"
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
    INPUT_WIDTH = 26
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
