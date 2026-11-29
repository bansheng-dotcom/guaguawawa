# -*- coding: utf-8 -*-
"""engines/diff_patch_engine.py - R15 薄适配器 → shared.engines.diff_patch_engine。

[L08] 局部差量层：供应链工件的 RFC 6902 Patch、增量热修与预计量守恒重算。
保留原类名 ERPDiffPatchEngine、原方法名 / 构造签名 / 返回结构。
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List

from shared.engines.diff_patch_engine import DiffPatchCore


class ERPDiffPatchEngine(DiffPatchCore):
    """RFC 6902 标准供应链局部差量热修引擎。"""

    ROLE = "r15-wagongying-erp"
    ENGINE = "ERPDiffPatchEngine"
    DIFF_STYLE = "shallow"
    APPLY_STYLE = "flat"
    PREV_VALUE = False

    def __init__(self):
        pass

    def create_patch(self, old_doc: Dict[str, Any], new_doc: Dict[str, Any]) -> List[Dict[str, Any]]:
        """计算两个字典间的 RFC 6902 补丁列表。"""
        return self._diff_shallow(old_doc, new_doc, prev_value=False)

    def apply_patch(self, target_doc: Dict[str, Any], patch_ops: List[Dict[str, Any]]) -> Dict[str, Any]:
        """应用 RFC 6902 补丁并无损更新目标对象。"""
        res = self._apply_flat(target_doc, patch_ops)

        # 局部热修后触发增量预计量守恒重算
        if any(k in res for k in ("actual_qty", "ordered_qty", "planned_qty", "reserved_qty")):
            actual = float(res.get("actual_qty", 0.0))
            ordered = float(res.get("ordered_qty", 0.0))
            planned = float(res.get("planned_qty", 0.0))
            reserved = float(res.get("reserved_qty", 0.0))
            res["projected_available"] = round(actual + ordered + planned - reserved, 4)

        return res

    def patch_line_item(
        self,
        order: Dict[str, Any],
        line_idx: int,
        field: str,
        new_val: Any,
    ) -> Dict[str, Any]:
        """对采购单/销售单的单行明细实施局部精准热修，并重算总额。"""
        updated = copy.deepcopy(order)
        items = updated.get("items", [])
        if 0 <= line_idx < len(items):
            items[line_idx][field] = new_val
            # 重新计算该行 line_total
            price = float(items[line_idx].get("price", items[line_idx].get("rate", 0.0)))
            qty = float(items[line_idx].get("quantity", items[line_idx].get("qty", 1.0)))
            items[line_idx]["amount"] = round(price * qty, 2)

            # 重新计算总额
            subtotal = sum(float(it.get("amount", float(it.get("price", 0.0)) * float(it.get("qty", 1.0)))) for it in items)
            updated["total_amount"] = round(subtotal, 2)
            updated["subtotal"] = round(subtotal, 2)

        return updated
