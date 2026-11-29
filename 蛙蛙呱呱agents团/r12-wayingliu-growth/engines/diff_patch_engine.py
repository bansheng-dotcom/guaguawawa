# -*- coding: utf-8 -*-
"""engines/diff_patch_engine.py - R12 薄适配器 → shared.engines.diff_patch_engine。

[L08] 局部差量层：增长策略/实验参数的 RFC 6902 差量补丁、条目热修与弹性重算。
保留原类名 GrowthDiffPatchEngine、原方法名 / 构造签名 / 返回结构。
"""
from __future__ import annotations

from typing import Any, Dict, List

from shared.engines.diff_patch_engine import DiffPatchCore


class GrowthDiffPatchEngine(DiffPatchCore):
    """增长运营策略与参数 RFC 6902 局部差量补丁与热修引擎。"""

    ROLE = "r12-wayingliu-growth"
    ENGINE = "GrowthDiffPatchEngine"
    DIFF_STYLE = "shallow"
    APPLY_STYLE = "depth2"
    PREV_VALUE = True

    def create_patch(self, old_state: Dict[str, Any], new_state: Dict[str, Any]) -> List[Dict[str, Any]]:
        """依据 RFC 6902 规范生成标准 JSON Patch 差量操作序列。"""
        return self._diff_shallow(old_state, new_state, prev_value=True)

    def apply_patch(self, target: Dict[str, Any], patches: List[Dict[str, Any]]) -> Dict[str, Any]:
        """将 JSON Patch 规范补丁应用到目标策略对象上，完成无损置换。"""
        return self._apply_depth2(target, patches)

    def patch_strategy_item(self, full_strategy: Dict[str, Any], key_path: str, new_value: Any) -> Dict[str, Any]:
        """条目级差量热修无损置换：直接热修指定策略项，保持其余参数不变。"""
        patch = [{"op": "replace", "path": f"/{key_path}", "value": new_value}]
        return self.apply_patch(full_strategy, patch)

    def recalculate_differential(
        self,
        base_budget: float,
        target_cac: float,
        updated_budget: float,
        updated_cac: float,
    ) -> Dict[str, Any]:
        """差量重算：参数热修后，增量计算目标获客规模、预算差额与 ROI 弹性变化。"""
        base_acquisitions = int(base_budget / target_cac) if target_cac > 0 else 0
        new_acquisitions = int(updated_budget / updated_cac) if updated_cac > 0 else 0
        delta_acquisitions = new_acquisitions - base_acquisitions
        delta_budget = round(updated_budget - base_budget, 2)

        return {
            "base_acquisitions": base_acquisitions,
            "new_acquisitions": new_acquisitions,
            "delta_acquisitions": delta_acquisitions,
            "delta_budget": delta_budget,
            "differential_applied": True,
        }
