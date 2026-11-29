# -*- coding: utf-8 -*-
"""R15 verify_loop：18 动作闭环矩阵（契约 × 执行 × 结构 × 评审门 四门全绿）。

每行四步验证：
1. 子进程真实运行 python agent.py <skill> <action> --input <examples 夹具>
2. contracts.validate_input + validate_output —— 契约双向校验（干净行硬门禁；
   脏行输入语义坏、允许契约放行，但输出结构必须仍合规）
3. review.review_packet —— T7 对抗评审（干净产出必须过评审）
4. ok 语义 —— result.ok == expect_ok 且 exit code 与 expect_ok 一致

共 36 行 = 18 干净 + 18 脏数据。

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
    ("procurement", "supplier", "supplier.json"),
    ("procurement", "rfq", "rfq.json"),
    ("procurement", "quotation", "quotation.json"),
    ("procurement", "purchase_order", "purchase_order.json"),
    ("procurement", "receipt", "receipt.json"),
    ("inventory", "item", "item.json"),
    ("inventory", "warehouse", "warehouse.json"),
    ("inventory", "bin", "bin.json"),
    ("inventory", "stock_entry", "stock_entry.json"),
    ("fulfillment", "sales_order", "sales_order.json"),
    ("fulfillment", "delivery", "delivery.json"),
    ("production", "bom", "bom.json"),
    ("production", "material_request", "material_request.json"),
    ("finance", "invoice", "invoice.json"),
    ("finance", "payment", "payment.json"),
    ("masterdata", "master_data", "master_data.json"),
    ("masterdata", "permission", "permission.json"),
    ("report", "report", "report.json"),
]
_DIRTY_ROWS = [
    ("procurement", "supplier", "supplier_dirty.json"),
    ("procurement", "rfq", "rfq_dirty.json"),
    ("procurement", "quotation", "quotation_dirty.json"),
    ("procurement", "purchase_order", "purchase_order_dirty.json"),
    ("procurement", "receipt", "receipt_dirty.json"),
    ("inventory", "item", "item_dirty.json"),
    ("inventory", "warehouse", "warehouse_dirty.json"),
    ("inventory", "bin", "bin_dirty.json"),
    ("inventory", "stock_entry", "stock_entry_dirty.json"),
    ("fulfillment", "sales_order", "sales_order_dirty.json"),
    ("fulfillment", "delivery", "delivery_dirty.json"),
    ("production", "bom", "bom_dirty.json"),
    ("production", "material_request", "material_request_dirty.json"),
    ("finance", "invoice", "invoice_dirty.json"),
    ("finance", "payment", "payment_dirty.json"),
    ("masterdata", "master_data", "master_data_dirty.json"),
    ("masterdata", "permission", "permission_dirty.json"),
    ("report", "report", "report_dirty.json"),
]


class _RoleVerifyLoop(VerifyLoopCore):
    ROLE = "R15"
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
