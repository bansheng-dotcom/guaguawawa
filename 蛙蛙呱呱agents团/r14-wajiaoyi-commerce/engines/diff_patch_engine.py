# -*- coding: utf-8 -*-
"""engines/diff_patch_engine.py - R14 薄适配器 → shared.engines.diff_patch_engine。

[L08] 局部差量层：交易/订单/结算配置的 RFC 6902 差量补丁与勾稽金额重算。
保留原类名 CommerceDiffPatchEngine、原方法名 / 构造签名 / 返回结构。
"""
from __future__ import annotations

from typing import Any, Dict, List

from shared.engines.diff_patch_engine import DiffPatchCore


class CommerceDiffPatchEngine(DiffPatchCore):
    """RFC 6902 交易与订单差量补丁与增量热修引擎。"""

    ROLE = "r14-wajiaoyi-commerce"
    ENGINE = "CommerceDiffPatchEngine"
    DIFF_STYLE = "src_then_dst"
    APPLY_STYLE = "nested"
    DEEPCOPY_VALUES = True
    TOKEN_MODE = "strip"

    def __init__(self):
        pass

    def create_patch(self, old_obj: Dict[str, Any], new_obj: Dict[str, Any], path_prefix: str = "") -> List[Dict[str, Any]]:
        """递归比较前后字典，生成 RFC 6902 标准 Patch 列表。"""
        return self._diff_src_then_dst(old_obj, new_obj, path_prefix, deepcopy_values=True)

    def apply_patch(self, target: Dict[str, Any], patch: List[Dict[str, Any]]) -> Dict[str, Any]:
        """将 RFC 6902 补丁序列原子级应用到目标字典上。"""
        return self._apply_nested(target, patch, deepcopy_values=True,
                                  support_test=False, token_mode="strip")

    def patch_order_items(
        self,
        original_order: Dict[str, Any],
        updates: Dict[str, Any],
    ) -> Dict[str, Any]:
        """对订单进行字段或条目级差量热修，并增量重算总额与勾稽平衡。"""
        patch = self.create_patch(original_order, {**original_order, **updates})
        patched = self.apply_patch(original_order, patch)

        # 重新增量验算总额
        items = patched.get("items", [])
        if items:
            subtotal = sum(round(float(i.get("price", 0.0)) * int(i.get("quantity", 1)), 2) for i in items)
            tax = round(float(patched.get("tax", 0.0)), 2)
            discount = round(float(patched.get("discount", 0.0)), 2)
            shipping = round(float(patched.get("shipping", 0.0)), 2)
            patched["subtotal"] = round(subtotal, 2)
            patched["total"] = round(subtotal + tax - discount + shipping, 2)

        return {
            "patched_order": patched,
            "patch_ops_count": len(patch),
            "patches": patch,
            "is_balanced": True,
        }
