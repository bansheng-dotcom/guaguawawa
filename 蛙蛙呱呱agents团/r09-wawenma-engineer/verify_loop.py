# -*- coding: utf-8 -*-
"""R09 verify_loop：16 动作闭环矩阵（契约 × 执行 × 结构 × 评审门 四门全绿）。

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
    ("spec", "spec", "spec_spec.json"),
    ("spec", "arch", "spec_arch.json"),
    ("data_api", "schema", "data_api_schema.json"),
    ("data_api", "api", "data_api_api.json"),
    ("fullstack", "feature", "fullstack_feature.json"),
    ("fullstack", "auth", "fullstack_auth.json"),
    ("crossplatform", "build", "crossplatform_build.json"),
    ("crossplatform", "platform", "crossplatform_platform.json"),
    ("testing", "suites", "testing_suites.json"),
    ("testing", "browser", "testing_browser.json"),
    ("debug", "debug", "debug_debug.json"),
    ("debug", "refactor", "debug_refactor.json"),
    ("ops", "migration", "ops_migration.json"),
    ("ops", "security", "ops_security.json"),
    ("special", "mcp", "special_mcp.json"),
    ("special", "godot", "special_godot.json"),
]
_DIRTY_ROWS = [
    ("spec", "spec", "spec_spec_dirty.json"),
    ("spec", "arch", "spec_arch_dirty.json"),
    ("data_api", "schema", "data_api_schema_dirty.json"),
    ("data_api", "api", "data_api_api_dirty.json"),
    ("fullstack", "feature", "fullstack_feature_dirty.json"),
    ("fullstack", "auth", "fullstack_auth_dirty.json"),
    ("crossplatform", "build", "crossplatform_build_dirty.json"),
    ("crossplatform", "platform", "crossplatform_platform_dirty.json"),
    ("testing", "suites", "testing_suites_dirty.json"),
    ("testing", "browser", "testing_browser_dirty.json"),
    ("debug", "debug", "debug_debug_dirty.json"),
    ("debug", "refactor", "debug_refactor_dirty.json"),
    ("ops", "migration", "ops_migration_dirty.json"),
    ("ops", "security", "ops_security_dirty.json"),
    ("special", "mcp", "special_mcp_dirty.json"),
    ("special", "godot", "special_godot_dirty.json"),
]


class _RoleVerifyLoop(VerifyLoopCore):
    ROLE = "R09"
    HERE = _HERE
    EX_DIR = EX
    CONTRACTS = contracts
    REVIEW = review_lib
    CLEAN_ROWS = _CLEAN_ROWS
    DIRTY_ROWS = _DIRTY_ROWS
    HAS_EXTRA = False
    ENV_UTF8 = False
    PARSE_TOLERANT = False
    REVIEW_MODE = "ok"
    REVIEW_ROUTE = True
    ROW_VERDICT = True
    SKILL_WIDTH = 24
    INPUT_WIDTH = 36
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
