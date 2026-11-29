# -*- coding: utf-8 -*-
"""L08 局部差量层 —— R05 薄适配器 → shared.engines.diff_patch_engine。

完整 RFC 6902 JSON Patch 算子、JSON Pointer 转义与差量反推。
保留原类名 ResearchDiffPatchEngine、原方法名 / 构造签名 / 返回结构；实现已
收敛到 `DiffPatchCore` 与共享指针工具。
"""
from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

from shared.engines.diff_patch_engine import (
    DiffPatchCore,
    add_r05,
    canonical_sha256,
    escape_token,
    list_index_r05,
    remove_r05,
    replace_r05,
    resolve_r05,
    split_pointer_r05,
    unescape_token,
)


class PatchError(Exception):
    """RFC 6902 补丁执行失败（路径非法、目标缺失、算子未知等）。"""


class PatchTestFailed(PatchError):
    """test 算子前置断言不成立（当前值与期望值不一致）。"""


def _unescape_token(token: str) -> str:
    """按 RFC 6901 反转义：先 ~1 → '/'，再 ~0 → '~'（顺序不可颠倒）。"""
    return unescape_token(token)


def _escape_token(token: str) -> str:
    """按 RFC 6901 转义：先 ~ → ~0，再 / → ~1（顺序不可颠倒）。"""
    return token.replace("~", "~0").replace("/", "~1")


def _parse_pointer(path: Any) -> List[str]:
    """把 JSON Pointer 解析为 token 列表；空串表示整个文档根。"""
    return split_pointer_r05(path, PatchError)


def _list_index(token: str, length: int, allow_end: bool = False) -> int:
    """把数组 token 解析为下标；"-" 追加语义单独处理。"""
    return list_index_r05(token, length, allow_end, PatchError)


class ResearchDiffPatchEngine(DiffPatchCore):
    """战略研究文档的 RFC 6902 差量引擎（apply / create_patch / 完整性摘要）。"""

    ROLE = "r05-washenyuan-research"
    ENGINE = "ResearchDiffPatchEngine"
    DIFF_STYLE = "r05"
    APPLY_STYLE = "pointer_r05"
    STRATEGY = "rfc6902_full"
    ERROR_CLASS = PatchError
    TEST_ERROR_CLASS = PatchTestFailed

    # ------------------------------------------------------------------
    # 文档读取
    # ------------------------------------------------------------------
    def _get(self, doc: Any, tokens: Sequence[str]) -> Any:
        return resolve_r05(doc, tokens, self.ERROR_CLASS)

    def _add(self, doc: Any, tokens: Sequence[str], value: Any) -> Any:
        return add_r05(doc, tokens, value, self.ERROR_CLASS)

    def _remove(self, doc: Any, tokens: Sequence[str]) -> Tuple[Any, Any]:
        return remove_r05(doc, tokens, self.ERROR_CLASS)

    def _replace(self, doc: Any, tokens: Sequence[str], value: Any) -> Any:
        return replace_r05(doc, tokens, value, self.ERROR_CLASS)

    # ------------------------------------------------------------------
    # 单算子/整包应用
    # ------------------------------------------------------------------
    def _apply_op(self, doc: Any, op: Any) -> Any:
        return self._r05_apply_op(doc, op)

    def apply(self, doc: Any, ops: Sequence[Dict[str, Any]]) -> Any:
        """应用 RFC 6902 算子序列，返回新文档（深拷贝，绝不污染原文档）。"""
        return self._apply_r05(doc, ops)

    # ------------------------------------------------------------------
    # 差量反推
    # ------------------------------------------------------------------
    def _diff(self, source: Any, target: Any, path: str,
              ops: List[Dict[str, Any]]) -> None:
        self._diff_r05(source, target, path, ops)

    def create_patch(self, source: Any, target: Any) -> List[Dict[str, Any]]:
        """递归比对两个版本文档，反推满足 apply(source, patch) == target 的补丁。"""
        ops: List[Dict[str, Any]] = []
        self._diff_r05(source, target, "", ops)
        return ops

    # ------------------------------------------------------------------
    # 完整性摘要
    # ------------------------------------------------------------------
    @staticmethod
    def _canonical_sha256(doc: Any) -> str:
        """规范化 JSON（ensure_ascii=False, sort_keys=True）后取 SHA256。"""
        return canonical_sha256(doc)

    @staticmethod
    def _describe(op: Dict[str, Any]) -> str:
        action = op.get("op")
        if action in ("move", "copy"):
            return f"{action.upper()} {op.get('from')} -> {op.get('path')}"
        if action == "test":
            return f"TEST {op.get('path')} == {op.get('value')!r}"
        if action == "remove":
            return f"REMOVE {op.get('path')}"
        return f"{str(action).upper()} {op.get('path')} -> {op.get('value')!r}"

    def apply_with_integrity(self, doc: Any,
                             ops: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        """应用补丁并返回改前/改后 SHA256 与人类可读的算子执行日志。"""
        ops_list = list(ops) if isinstance(ops, (list, tuple)) else []
        sha_before = self._canonical_sha256(doc)
        patched = self.apply(doc, ops_list)
        sha_after = self._canonical_sha256(patched)
        return {
            "doc": patched,
            "applied": [self._describe(op) for op in ops_list],
            "sha256_before": sha_before,
            "sha256_after": sha_after,
            "changed": sha_before != sha_after,
        }
