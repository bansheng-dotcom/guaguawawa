# -*- coding: utf-8 -*-
"""engines/diff_patch_engine.py - R11 薄适配器 → shared.engines.diff_patch_engine。

[L08] 局部差量层：文案/策略快照的 RFC 6902 差量补丁、段落热修与切片重算。
保留原类名 ContentDiffPatchEngine、原方法名 / 构造签名 / 返回结构。
"""
from __future__ import annotations

from typing import Any, Dict, List

from shared.engines.diff_patch_engine import DiffPatchCore


class ContentDiffPatchEngine(DiffPatchCore):
    """文案运营 RFC 6902 局部差量补丁与热修引擎。"""

    ROLE = "r11-wadianti-copy"
    ENGINE = "ContentDiffPatchEngine"
    DIFF_STYLE = "shallow"
    APPLY_STYLE = "flat"
    PREV_VALUE = True

    def create_patch(self, old_state: Dict[str, Any], new_state: Dict[str, Any]) -> List[Dict[str, Any]]:
        """依据 RFC 6902 生成标准增量补丁序列。"""
        return self._diff_shallow(old_state, new_state, prev_value=True)

    def apply_patch(self, target: Dict[str, Any], patches: List[Dict[str, Any]]) -> Dict[str, Any]:
        """将 JSON Patch 规范补丁应用到目标文案对象上。"""
        return self._apply_flat(target, patches, direct_key=True)

    def patch_paragraph(self, full_text: str, target_idx: int, replacement: str) -> str:
        """段落级局部热修：仅替换指定段落，不破坏上下文结构。"""
        paragraphs = full_text.split("\n\n")
        if 0 <= target_idx < len(paragraphs):
            paragraphs[target_idx] = replacement
        else:
            paragraphs.append(replacement)
        return "\n\n".join(paragraphs)

    def recalculate_slice(
        self,
        full_text: str,
        section_target: str,
        new_snippet: str,
    ) -> Dict[str, Any]:
        """局部切片差量重算：微调段落后，增量计算受影响字数与阅读时长变化。"""
        old_chars = len(full_text)
        new_text = full_text.replace(section_target, new_snippet, 1) if section_target in full_text else full_text + "\n\n" + new_snippet
        new_chars = len(new_text)
        delta_chars = new_chars - old_chars

        return {
            "old_char_count": old_chars,
            "new_char_count": new_chars,
            "delta_chars": delta_chars,
            "patched_text": new_text,
            "differential_applied": True,
        }
