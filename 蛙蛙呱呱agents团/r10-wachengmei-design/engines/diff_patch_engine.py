# -*- coding: utf-8 -*-
"""engines/diff_patch_engine.py - R10 薄适配器 → shared.engines.diff_patch_engine。

[L08] 局部差量重绘与补丁层：属性级 RFC 6902 差量 + 图像语义遮罩局部重绘。
保留原类名 VisualDiffPatchEngine、原方法名 / 构造签名 / 返回结构。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from engines.inpaint import InpaintEditEngine
from shared.engines.diff_patch_engine import DiffPatchCore


class VisualDiffPatchEngine(DiffPatchCore):
    """L08 视觉规格与图像差量补丁引擎。"""

    ROLE = "r10-wachengmei-design"
    ENGINE = "VisualDiffPatchEngine"
    DIFF_STYLE = "src_then_dst"
    APPLY_STYLE = "nested"
    DEEPCOPY_VALUES = False
    SUPPORT_TEST = False
    TOKEN_MODE = "drop_empty"

    def create_patch(self, src: Dict[str, Any], dst: Dict[str, Any], path: str = "") -> List[Dict[str, Any]]:
        """计算两份设计规格之间的 RFC 6902 JSON Patch 差量补丁。"""
        return self._diff_src_then_dst(src, dst, path, deepcopy_values=False)

    def apply_patch(self, doc: Dict[str, Any], patch: List[Dict[str, Any]]) -> Dict[str, Any]:
        """应用 RFC 6902 补丁到目标设计规格上。"""
        return self._apply_nested(doc, patch, deepcopy_values=False,
                                  support_test=False, token_mode="drop_empty")

    def incremental_edit_image(
        self,
        image_path: str,
        instruction: str,
        output_dir: str,
        target_region: str = "background",
        preferred_engine: Optional[str] = None
    ) -> Dict[str, Any]:
        """执行语义级局部遮罩图像增量重绘。"""
        return InpaintEditEngine.edit_image(
            image_path=image_path,
            instruction=instruction,
            output_dir=output_dir,
            target_region=target_region,
            preferred_engine=preferred_engine
        )
