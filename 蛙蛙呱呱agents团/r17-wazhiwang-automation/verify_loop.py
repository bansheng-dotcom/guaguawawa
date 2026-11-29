# -*- coding: utf-8 -*-
"""R17 verify_loop：16 动作闭环矩阵（契约 × 执行 × 结构 × 评审门 四门全绿）。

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
    ("integration", "workflow", "workflow.json"),
    ("integration", "credential", "credential.json"),
    ("webhook", "webhook", "webhook.json"),
    ("webhook", "event", "event.json"),
    ("mapping", "mapping", "mapping.json"),
    ("mapping", "table", "table.json"),
    ("schedule", "schedule", "schedule.json"),
    ("schedule", "batch", "batch.json"),
    ("approval", "approval", "approval.json"),
    ("approval", "publish", "publish.json"),
    ("retry", "retry", "retry.json"),
    ("retry", "errorflow", "errorflow.json"),
    ("aiworkflow", "aiagent", "aiagent.json"),
    ("aiworkflow", "model", "model.json"),
    ("audit", "audit", "audit.json"),
    ("audit", "runlog", "runlog.json"),
]
_DIRTY_ROWS = [
    ("integration", "workflow", "workflow_dirty.json"),
    ("integration", "credential", "credential_dirty.json"),
    ("webhook", "webhook", "webhook_dirty.json"),
    ("webhook", "event", "event_dirty.json"),
    ("mapping", "mapping", "mapping_dirty.json"),
    ("mapping", "table", "table_dirty.json"),
    ("schedule", "schedule", "schedule_dirty.json"),
    ("schedule", "batch", "batch_dirty.json"),
    ("approval", "approval", "approval_dirty.json"),
    ("approval", "publish", "publish_dirty.json"),
    ("retry", "retry", "retry_dirty.json"),
    ("retry", "errorflow", "errorflow_dirty.json"),
    ("aiworkflow", "aiagent", "aiagent_dirty.json"),
    ("aiworkflow", "model", "model_dirty.json"),
    ("audit", "audit", "audit_dirty.json"),
    ("audit", "runlog", "runlog_dirty.json"),
]


class _RoleVerifyLoop(VerifyLoopCore):
    ROLE = "R17"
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
    INPUT_WIDTH = 30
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
