# -*- coding: utf-8 -*-
"""R07 verify_loop：29 动作闭环矩阵（契约 × 执行 × 结构 × 评审门 四门全绿）。

每行四步验证（对齐 SOP 第八节「smoke ≠ 闭环」）：
1. 子进程真实运行 python agent.py <skill> <action> --input <examples 夹具>
2. contracts.validate_input + validate_output —— 契约双向校验（干净行硬门禁；
   脏行输入语义坏、允许契约放行，但输出结构必须仍合规）
3. review.review_packet —— T7 对抗评审（干净产出必须过评审）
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

# 行结构：(skill, action, input 文件名, 额外 CLI 参数)
# 干净行：expect_ok=True，full_check=True（契约双向 + 评审全硬门禁）
_CLEAN_ROWS: List[tuple] = [
    ("discover", "jobstory", "jobstory.json", ()),
    ("discover", "discover", "discover.json", ()),
    ("discover", "interview", "interview.json", ()),
    ("ost", "ost", "ost.json", ()),
    ("ost", "poc", "poc.json", ()),
    ("ost", "assumption", "assumption.json", ()),
    ("ost", "research", "research.json", ()),
    ("prd", "prd", "prd.json", ()),
    ("prd", "story", "story_user.json", ("--kind", "user")),
    ("prd", "acceptance", "acceptance.json", ()),
    ("priority", "opportunity", "opportunity.json", ()),
    ("priority", "ice", "ice.json", ()),
    ("priority", "rice", "rice.json", ()),
    ("priority", "backlog", "backlog.json", ()),
    ("roadmap", "roadmap", "roadmap.json", ()),
    ("roadmap", "releasenotes", "releasenotes.json", ()),
    ("roadmap", "premortem", "premortem.json", ()),
    ("metrics", "northstar", "northstar.json", ()),
    ("metrics", "metrics", "metrics.json", ()),
    ("metrics", "okr", "okr.json", ()),
    ("metrics", "vision", "vision.json", ()),
    ("metrics", "canvas", "canvas.json", ()),
    ("techbrief", "techbrief", "techbrief.json", ()),
    ("techbrief", "uibrief", "uibrief.json", ()),
    ("techbrief", "codetoprd", "codetoprd.json", ()),
    ("techbrief", "releasegate", "releasegate.json", ()),
    ("decision", "decision", "decision.json", ()),
    ("decision", "demand", "demand.json", ()),
    ("decision", "experience", "experience.json", ()),
]

# 脏行：expect_ok=False，exit=1，full_check=False（只要求输出结构合规）
_DIRTY_ROWS: List[tuple] = [
    ("discover", "jobstory", "jobstory_dirty.json", ()),
    ("discover", "discover", "discover_dirty.json", ()),
    ("discover", "interview", "interview_dirty.json", ()),
    ("ost", "ost", "ost_dirty.json", ()),
    ("ost", "poc", "poc_dirty.json", ()),
    ("ost", "assumption", "assumption_dirty.json", ()),
    ("ost", "research", "research_dirty.json", ()),
    ("prd", "prd", "prd_dirty.json", ()),
    ("prd", "story", "story_user_dirty.json", ("--kind", "user")),
    ("prd", "acceptance", "acceptance_dirty.json", ()),
    ("priority", "opportunity", "opportunity_dirty.json", ()),
    ("priority", "ice", "ice_dirty.json", ()),
    ("priority", "rice", "rice_dirty.json", ()),
    ("priority", "backlog", "backlog_dirty.json", ()),
    ("roadmap", "roadmap", "roadmap_dirty.json", ()),
    ("roadmap", "releasenotes", "releasenotes_dirty.json", ()),
    ("roadmap", "premortem", "premortem_dirty.json", ()),
    ("metrics", "northstar", "northstar_dirty.json", ()),
    ("metrics", "metrics", "metrics_dirty.json", ()),
    ("metrics", "okr", "okr_dirty.json", ()),
    ("metrics", "vision", "vision_dirty.json", ()),
    ("metrics", "canvas", "canvas_dirty.json", ()),
    ("techbrief", "techbrief", "techbrief_dirty.json", ()),
    ("techbrief", "uibrief", "uibrief_dirty.json", ()),
    ("techbrief", "codetoprd", "codetoprd_dirty.json", ()),
    ("techbrief", "releasegate", "releasegate_dirty.json", ()),
    ("decision", "decision", "decision_dirty.json", ()),
    ("decision", "demand", "demand_dirty.json", ()),
    ("decision", "experience", "experience_dirty.json", ()),
]


class _RoleVerifyLoop(VerifyLoopCore):
    ROLE = "R07"
    HERE = _HERE
    EX_DIR = EX
    CONTRACTS = contracts
    REVIEW = review_lib
    CLEAN_ROWS = _CLEAN_ROWS
    DIRTY_ROWS = _DIRTY_ROWS
    HAS_EXTRA = True
    ENV_UTF8 = False
    PARSE_TOLERANT = False
    REVIEW_MODE = "verdict"
    REVIEW_ROUTE = False
    ROW_VERDICT = False
    SKILL_WIDTH = 22
    INPUT_WIDTH = 28
    CLI_FIELD = "exit"
    TIMEOUT = 60


_impl = _RoleVerifyLoop()
MATRIX: List[Dict[str, Any]] = _impl.build_matrix()
_RoleVerifyLoop.MATRIX = MATRIX


def _run_subprocess(skill: str, action: str, input_path: str, extra: List[str]):
    return _impl.run_subprocess_step(skill, action, input_path, extra)


def run_all() -> Dict[str, Any]:
    return _impl.run_matrix()


def _cli() -> int:
    return _impl.cli_matrix()


if __name__ == "__main__":
    raise SystemExit(_cli())
