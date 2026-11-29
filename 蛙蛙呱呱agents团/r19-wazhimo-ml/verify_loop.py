# -*- coding: utf-8 -*-
"""R19 verify_loop：14 动作闭环矩阵（契约 × 执行 × 结构 × 评审门 四门全绿）。

每行四步验证：
1. 子进程真实运行 python agent.py <skill> <action> --input <examples 夹具>
2. contracts.validate_input + validate_output —— 契约双向校验（干净行硬门禁；
   脏行输入语义坏、允许契约放行，但输出结构必须仍合规）
3. review.review_packet —— T7 对抗评审（干净产出必须过评审）
4. ok 语义 —— result.ok == expect_ok 且 exit code 与 expect_ok 一致

共 28 行 = 14 干净 + 14 脏数据。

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
    ("tracking", "experiment", "tracking_experiment.json"),
    ("tracking", "run", "tracking_run.json"),
    ("registry", "register", "registry_register.json"),
    ("registry", "version", "registry_version.json"),
    ("evaluation", "dataset", "evaluation_dataset.json"),
    ("evaluation", "scorer", "evaluation_scorer.json"),
    ("trace", "analyze", "trace_analyze.json"),
    ("trace", "retrieval", "trace_retrieval.json"),
    ("release", "regression", "release_regression.json"),
    ("release", "candidate", "release_candidate.json"),
    ("monitor", "metrics", "monitor_metrics.json"),
    ("monitor", "drift", "monitor_drift.json"),
    ("modelcard", "card", "modelcard_card.json"),
    ("modelcard", "asset", "modelcard_asset.json"),
]
_DIRTY_ROWS = [
    ("tracking", "experiment", "tracking_experiment_dirty.json"),
    ("tracking", "run", "tracking_run_dirty.json"),
    ("registry", "register", "registry_register_dirty.json"),
    ("registry", "version", "registry_version_dirty.json"),
    ("evaluation", "dataset", "evaluation_dataset_dirty.json"),
    ("evaluation", "scorer", "evaluation_scorer_dirty.json"),
    ("trace", "analyze", "trace_analyze_dirty.json"),
    ("trace", "retrieval", "trace_retrieval_dirty.json"),
    ("release", "regression", "release_regression_dirty.json"),
    ("release", "candidate", "release_candidate_dirty.json"),
    ("monitor", "metrics", "monitor_metrics_dirty.json"),
    ("monitor", "drift", "monitor_drift_dirty.json"),
    ("modelcard", "card", "modelcard_card_dirty.json"),
    ("modelcard", "asset", "modelcard_asset_dirty.json"),
]


class _RoleVerifyLoop(VerifyLoopCore):
    ROLE = "R19"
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
    INPUT_WIDTH = 34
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
