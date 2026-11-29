# -*- coding: utf-8 -*-
"""L08 局部差量层 —— R06 薄适配器 → shared.engines.diff_patch_engine。

RFC 6901 / 6902 差分补丁、逆补丁回滚与局部切片重算。
保留原类名 AnalysisDiffPatchEngine、原方法名 / 构造签名 / 返回结构。
"""
from __future__ import annotations

from typing import Any, Dict, List

from shared.engines.diff_patch_engine import (
    DiffPatchCore,
    add_r06,
    apply_op_r06,
    build_pointer_r06,
    escape_token,
    get_r06,
    parse_pointer_r06,
    remove_r06,
    unescape_token,
)


class PatchApplyError(RuntimeError):
    """JSON Patch 应用失败。"""


class PatchTestFailed(PatchApplyError):
    """test 算子断言失败。"""


def _escape(token: str) -> str:
    return escape_token(token)


def _unescape(token: str) -> str:
    return unescape_token(token)


class AnalysisDiffPatchEngine(DiffPatchCore):
    """局部差量重算与 JSON Patch 补丁引擎。"""

    ROLE = "r06-wadeqing-analyst"
    ENGINE = "AnalysisDiffPatchEngine"
    DIFF_STYLE = "r06"
    APPLY_STYLE = "pointer_r06"
    STRATEGY = "rfc6902_inverse"
    ERROR_CLASS = PatchApplyError
    TEST_ERROR_CLASS = PatchTestFailed

    # ------------------------------------------------------------------ #
    # RFC 6901 指针
    # ------------------------------------------------------------------ #
    @staticmethod
    def parse_pointer(pointer: str) -> List[str]:
        return parse_pointer_r06(pointer, PatchApplyError)

    @staticmethod
    def build_pointer(tokens: List[str]) -> str:
        return build_pointer_r06(tokens)

    def _get(self, root: Any, tokens: List[str]) -> Any:
        return get_r06(root, tokens, self.ERROR_CLASS)

    # ------------------------------------------------------------------ #
    # 差量生成
    # ------------------------------------------------------------------ #
    def create_patch(self, old_state: Any, new_state: Any,
                     path: str = "") -> List[Dict[str, Any]]:
        """递归计算两份快照之间的 RFC 6902 差量 Patch。"""
        return self._diff_r06(old_state, new_state, path)

    # ------------------------------------------------------------------ #
    # 算子实现
    # ------------------------------------------------------------------ #
    def _add(self, root: Any, tokens: List[str], value: Any) -> Any:
        return add_r06(root, tokens, value, self.ERROR_CLASS)

    def _remove(self, root: Any, tokens: List[str]) -> Any:
        return remove_r06(root, tokens, self.ERROR_CLASS)

    def _apply_one(self, root: Any, patch: Dict[str, Any]) -> Any:
        return apply_op_r06(root, patch, self.ERROR_CLASS, self.TEST_ERROR_CLASS)

    def apply_patch(self, target: Any, patches: List[Dict[str, Any]]) -> Any:
        """将补丁应用到目标状态上（RFC 6902 完整语义）。"""
        return self._apply_r06(target, patches)

    # ------------------------------------------------------------------ #
    # 逆补丁
    # ------------------------------------------------------------------ #
    def _resolved_add_path(self, state: Any, tokens: List[str]) -> str:
        """把 add 的 '-' 追加指针解析为具体下标，便于生成可回放的逆补丁。"""
        return self._resolved_add_path_r06(state, tokens)

    def invert_patch(self, old_state: Any, patches: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """生成逆补丁，可把 new_state 无损回滚为 old_state。"""
        return self._invert_r06(old_state, patches)

    def apply_and_verify(self, target: Any, patches: List[Dict[str, Any]]) -> Dict[str, Any]:
        """应用差量并生成逆补丁，返回可回滚的变更凭据。"""
        new_state = self.apply_patch(target, patches)
        inverse = self.invert_patch(target, patches)
        restored = self.apply_patch(new_state, inverse)
        return {
            "new_state": new_state,
            "inverse_patch": inverse,
            "roundtrip_exact": restored == target,
            "ops_count": len(patches),
        }

    # ------------------------------------------------------------------ #
    # 局部切片重算
    # ------------------------------------------------------------------ #
    def recalculate_slice(self, dataset: List[Dict[str, Any]], filter_col: str,
                          filter_val: Any, metric_col: str) -> Dict[str, Any]:
        """局部切片下钻差量计算：仅计算满足过滤条件的局部切片指标。"""
        matched = [r for r in dataset if str(r.get(filter_col, "")) == str(filter_val)]
        if not matched:
            return {"slice_filter": {filter_col: filter_val}, "count": 0, "sum": 0.0, "mean": 0.0}

        vals = [float(r.get(metric_col, 0.0)) for r in matched if r.get(metric_col) is not None]
        total = sum(vals)
        mean_val = (total / len(vals)) if vals else 0.0
        return {
            "slice_filter": {filter_col: filter_val},
            "count": len(vals),
            "sum": round(total, 4),
            "mean": round(mean_val, 4),
            "differential_recalculated": True,
        }
