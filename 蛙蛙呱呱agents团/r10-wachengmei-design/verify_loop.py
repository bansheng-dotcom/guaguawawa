# -*- coding: utf-8 -*-
"""R10 verify_loop：13 动作闭环矩阵（契约 × 执行 × 结构 × 评审门 四门全绿）。

每行四步验证：
1. 子进程真实运行 python agent.py <skill> <action> --input <examples 夹具>
2. contracts.validate_input + validate_output —— 契约双向校验（干净行硬门禁；
   脏行输入语义坏、允许契约放行，但输出结构必须仍合规）
3. review.review_packet —— T7 对抗评审（干净产出必须过评审）
4. ok 语义 —— result.ok == expect_ok 且 exit code 与 expect_ok 一致

注：probe 动作（imaging/media/transcribe）无输入夹具、恒 ok=true（如实降级），
不在本矩阵内，由 run_tests.py 单独断言。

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
    ("imagegen", "prompt", "prompt.json"),
    ("imagegen", "style", "style.json"),
    ("logo", "logo", "logo.json"),
    ("logo", "favicon", "favicon.json"),
    ("uiux", "screen", "screen.json"),
    ("uiux", "ux", "ux.json"),
    ("brand", "vi", "vi.json"),
    ("brand", "token", "token.json"),
    ("motion", "motion", "motion.json"),
    ("motion", "prototype", "prototype.json"),
    ("imaging", "edit", "edit.json"),
    ("media", "media", "media.json"),
    ("transcribe", "transcribe", "transcribe.json"),
    ("render", "poster", "poster.json"),
]
_DIRTY_ROWS = [
    ("imagegen", "prompt", "prompt_dirty.json"),
    ("imagegen", "style", "style_dirty.json"),
    ("logo", "logo", "logo_dirty.json"),
    ("logo", "favicon", "favicon_dirty.json"),
    ("uiux", "screen", "screen_dirty.json"),
    ("uiux", "ux", "ux_dirty.json"),
    ("brand", "vi", "vi_dirty.json"),
    ("brand", "token", "token_dirty.json"),
    ("motion", "motion", "motion_dirty.json"),
    ("motion", "prototype", "prototype_dirty.json"),
    ("imaging", "edit", "edit_dirty.json"),
    ("media", "media", "media_dirty.json"),
    ("transcribe", "transcribe", "transcribe_dirty.json"),
    ("render", "poster", "poster_dirty.json"),
]


class _RoleVerifyLoop(VerifyLoopCore):
    ROLE = "R10"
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
