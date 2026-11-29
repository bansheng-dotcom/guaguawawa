# -*- coding: utf-8 -*-
"""engines/diff_patch_engine.py - R17 薄适配器 → shared.engines.diff_patch_engine。

[L08] 局部差量层：自动化工作流 JSON Patch 热修与 test 断言保护。
保留原类名 AutomationDiffPatchEngine / DiffPatchEngine、原方法名 / 构造签名 / 返回结构。
"""
from __future__ import annotations

from typing import Any, Dict, List

from shared.engines.diff_patch_engine import DiffPatchCore


class AutomationDiffPatchEngine(DiffPatchCore):
    """RFC 6902 JSON Patch 局部差量计算与热修引擎。"""

    ROLE = "r17-wazhiwang-automation"
    ENGINE = "AutomationDiffPatchEngine"
    DIFF_STYLE = "sorted_union"
    APPLY_STYLE = "nested"
    DEEPCOPY_VALUES = False
    SUPPORT_TEST = True
    TOKEN_MODE = "strip"

    def __init__(self):
        pass

    def create_patch(self, old_doc: Dict[str, Any], new_doc: Dict[str, Any], prefix: str = "") -> List[Dict[str, Any]]:
        """基于 RFC 6902 计算字典之间的最小差量补丁操作列表。"""
        return self._diff_sorted_union(old_doc, new_doc, prefix)

    def apply_patch(self, doc: Dict[str, Any], patch: List[Dict[str, Any]]) -> Dict[str, Any]:
        """将 RFC 6902 补丁列表无损应用到现有工作流字典中。"""
        return self._apply_nested(
            doc, patch, deepcopy_values=False, support_test=True, token_mode="strip",
            test_message="RFC 6902 Test Op Failed at {path}: {actual} != {expected}")


# 别名兼容
DiffPatchEngine = AutomationDiffPatchEngine
