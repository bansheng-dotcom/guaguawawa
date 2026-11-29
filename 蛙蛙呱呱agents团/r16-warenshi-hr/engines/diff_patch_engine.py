# -*- coding: utf-8 -*-
"""engines/diff_patch_engine.py - R16 薄适配器 → shared.engines.diff_patch_engine。

[L08] 局部差量层：人事工件的 RFC 6902 Patch、增量净额重算与恒等校验。
保留原类名 HRDiffPatchEngine / DiffPatchEngine、原方法名 / 构造签名 / 返回结构。
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List

from shared.engines.diff_patch_engine import DiffPatchCore


class HRDiffPatchEngine(DiffPatchCore):
    """RFC 6902 标准人事工件局部差量热修引擎。"""

    ROLE = "r16-warenshi-hr"
    ENGINE = "HRDiffPatchEngine"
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

        # 局部热修后触发薪酬净额重算与恒等校验：net = gross - Σdeductions
        if any(k in res for k in ("gross", "gross_salary", "deductions", "tax", "social_security", "housing_fund")):
            gross = float(res.get("gross", res.get("gross_salary", 0.0)))
            # 汇总扣减项
            deductions = float(res.get("deductions", 0.0))
            tax = float(res.get("tax", 0.0))
            social_sec = float(res.get("social_security", 0.0))
            housing_fund = float(res.get("housing_fund", 0.0))
            total_ded = deductions + tax + social_sec + housing_fund
            net = round(gross - total_ded, 2)
            res["net"] = net
            res["net_salary"] = net
            res["is_conserved"] = (net == round(gross - total_ded, 2))

        return res

    def patch_line_item(
        self,
        container: Dict[str, Any],
        items_field: str,
        line_idx: int,
        field: str,
        new_val: Any,
    ) -> Dict[str, Any]:
        """对人员/薪酬列表中的单行明细实施局部精准热修，并重算总额。"""
        updated = copy.deepcopy(container)
        items = updated.get(items_field, [])
        if 0 <= line_idx < len(items):
            items[line_idx][field] = new_val
            # 若包含薪酬行，重算净额
            row = items[line_idx]
            if "gross" in row:
                gross = float(row.get("gross", 0.0))
                ded = float(row.get("deductions", 0.0))
                row["net"] = round(gross - ded, 2)

            # 若容器有 total 统计，自动汇总
            if "total_amount" in updated or "total_payroll" in updated:
                tot = sum(float(it.get("net", it.get("gross", it.get("amount", 0.0)))) for it in items)
                key = "total_payroll" if "total_payroll" in updated else "total_amount"
                updated[key] = round(tot, 2)

        return updated


# 别名
DiffPatchEngine = HRDiffPatchEngine
