# -*- coding: utf-8 -*-
"""engines/diff_patch_engine.py - R08 薄适配器 → shared.engines.diff_patch_engine。

[L08] 局部差量层：RFC 6902 组件 Patch 与增量 Diff。
保留原类名 DiffPatchEngine、原方法名 / 构造签名 / 返回结构；实现已收敛到
`DiffPatchCore`，差异仅由类属性与策略参数表达。
"""
from __future__ import annotations

from typing import Any, Dict, List

from shared.engines.diff_patch_engine import DiffPatchCore


class DiffPatchEngine(DiffPatchCore):
    """R08 L08 基于 RFC 6902 的局部差量补丁与无损置换引擎。"""

    ROLE = "r08-wajiancheng-mvp"
    ENGINE = "DiffPatchEngine"
    DIFF_STYLE = "sorted_union"
    APPLY_STYLE = "nested"
    DEEPCOPY_VALUES = True
    SUPPORT_TEST = False
    TOKEN_MODE = "drop_empty"

    def __init__(self):
        self.version = "1.0.0"

    def create_patch(self, original: Dict[str, Any], target: Dict[str, Any], prefix: str = "") -> List[Dict[str, Any]]:
        """计算两个工件字典之间的 RFC 6902 差量 Patch 操作集。"""
        return self._diff_sorted_union(original, target, prefix)

    def apply_patch(self, doc: Dict[str, Any], patch_ops: List[Dict[str, Any]]) -> Dict[str, Any]:
        """将 RFC 6902 补丁操作集应用至目标工件。"""
        return self._apply_nested(doc, patch_ops, deepcopy_values=True,
                                  support_test=False, token_mode="drop_empty")
