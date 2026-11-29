# -*- coding: utf-8 -*-
"""engines/diff_patch_engine.py - R13 薄适配器 → shared.engines.diff_patch_engine。

[L08] 局部差量层：客户画像 / 健康参数的 RFC 6902 差量补丁与增量分值重算。
保留原类名 CsmDiffPatchEngine、原方法名 / 构造签名 / 返回结构。
"""
from __future__ import annotations

from typing import Any, Dict, List

from shared.engines.diff_patch_engine import DiffPatchCore


class CsmDiffPatchEngine(DiffPatchCore):
    """RFC 6902 客户成功差量补丁与无损增量热修引擎。"""

    ROLE = "r13-wakecheng-csm"
    ENGINE = "CsmDiffPatchEngine"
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
        """将 RFC 6902 补丁序列应用到目标字典上。"""
        return self._apply_nested(target, patch, deepcopy_values=True,
                                  support_test=False, token_mode="strip")

    def calculate_health_delta(
        self, old_health: Dict[str, float], patch: List[Dict[str, Any]], weights: Dict[str, float]
    ) -> Dict[str, Any]:
        """计算补丁对综合健康分造成的差量影响。"""
        new_health = self.apply_patch(old_health, patch)

        total_w = sum(weights.values()) or 100.0
        old_score = sum(old_health.get(k, 0.0) * (weights.get(k, 0.0) / total_w) for k in weights)
        new_score = sum(new_health.get(k, 0.0) * (weights.get(k, 0.0) / total_w) for k in weights)

        delta = round(new_score - old_score, 2)
        return {
            "old_score": round(old_score, 2),
            "new_score": round(new_score, 2),
            "delta": delta,
            "direction": "IMPROVED" if delta > 0 else ("DEGRADED" if delta < 0 else "UNCHANGED"),
        }
