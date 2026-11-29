# -*- coding: utf-8 -*-
"""engines/diff_patch_engine.py - R07 薄适配器 → shared.engines.diff_patch_engine。

L08 局部差量层 (RFC 6902 JSON Patch for PRD)。
保留 `JSONPointer` / `PRDPatchEngine` / `PatchError` / `PatchTestFailed` 与
模块级工具函数；指针与补丁应用机制已收敛到 `JSONPointerCore` / `DiffPatchCore`。
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from shared.engines.diff_patch_engine import (
    DiffPatchCore,
    JSONPointerCore,
    apply_json_pointer_ops,
    escape_token,
    write_json_atomic,
)

__all__ = ["JSONPointer", "PatchTestFailed", "PatchError", "PRDPatchEngine"]

PATCH_SCHEMA = "pm.prd.patch/v1"
_MISSING = object()


class PatchError(Exception):
    """JSON Patch 语义错误（路径不存在 / 非法算子等）。"""


class PatchTestFailed(PatchError):
    """RFC 6902 `test` 算子失败：文档与期望值不符，必须阻断。"""


class JSONPointer(JSONPointerCore):
    """RFC 6901 JSON Pointer：解析、取值、写值、删值。"""

    ERROR_CLASS = PatchError


class PRDPatchEngine(DiffPatchCore):
    """RFC 6902 增量热修引擎（PRD 条目级）。"""

    ROLE = "r07-wademing-pm"
    ENGINE = "PRDPatchEngine"
    DIFF_STYLE = "r07"
    APPLY_STYLE = "pointer_r07"
    STRATEGY = "rfc6902_prd"
    ERROR_CLASS = PatchError
    TEST_ERROR_CLASS = PatchTestFailed
    OPS = ("add", "remove", "replace", "move", "copy", "test")

    def apply(self, document: Any, operations: List[Dict[str, Any]],
              strict: bool = True) -> Tuple[Any, List[Dict[str, Any]]]:
        """应用 JSON Patch，返回 (新文档, 执行日志)。原文档不被修改。"""
        return apply_json_pointer_ops(document, operations, JSONPointer, self.ERROR_CLASS,
                                      strict, PatchTestFailed)

    def diff(self, original: Any, modified: Any,
             pointer: str = "") -> List[Dict[str, Any]]:
        """递归求最小差量（对象按 key，数组按下标 + 末尾增删）。"""
        return self._diff_r07(original, modified, pointer)

    # ------------------------------------------------------------------ #
    # 统计与导出
    # ------------------------------------------------------------------ #
    @staticmethod
    def _leaf_map(node: Any, pointer: str = "",
                  out: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        out = out if out is not None else {}
        if isinstance(node, dict):
            for k, v in node.items():
                PRDPatchEngine._leaf_map(v, f"{pointer}/{_escape(k)}", out)
        elif isinstance(node, list):
            for idx, v in enumerate(node):
                PRDPatchEngine._leaf_map(v, f"{pointer}/{idx}", out)
        else:
            out[pointer] = node
        return out

    @staticmethod
    def _is_covered(path: str, op_paths: List[str]) -> bool:
        """被算子覆盖：路径相等、位于算子子树内、或算子作用在该路径的祖先上。"""
        for op_path in op_paths:
            if not op_path:
                return True
            if path == op_path:
                return True
            if path.startswith(op_path.rstrip("/") + "/"):
                return True
            if op_path.startswith(path.rstrip("/") + "/"):
                return True
        return False

    def stats(self, original: Any, patched: Any,
              operations: List[Dict[str, Any]]) -> Dict[str, Any]:
        """字段级零漂移证明：逐叶子比对，未被算子覆盖的改动一律计入 drift。"""
        before = self._leaf_map(original)
        after = self._leaf_map(patched)
        common = set(before) & set(after)
        changed_common = sorted(p for p in common if before[p] != after[p])
        added = set(after) - set(before)
        removed = set(before) - set(after)
        op_paths = [str(op.get("path", "")) for op in operations
                    if op.get("op") in ("add", "remove", "replace", "move", "copy")]
        drift = [p for p in changed_common if not self._is_covered(p, op_paths)]
        patch_bytes = len(json.dumps(operations, ensure_ascii=False).encode("utf-8"))
        full_bytes = len(json.dumps(patched, ensure_ascii=False).encode("utf-8"))
        return {
            "operations": len(operations),
            "touched_paths": sorted({p for p in op_paths}),
            "changed_paths": len(set(op_paths)),
            "common_leaves": len(common),
            "changed_common_leaves": changed_common,
            "added_leaves": len(added),
            "removed_leaves": len(removed),
            "untouched_drift": drift,
            "untouched_drift_count": len(drift),
            "untouched_ratio": round((len(common) - len(changed_common))
                                     / max(len(common), 1), 4),
            "unaffected_ratio": round(1.0 - len(set(op_paths))
                                      / max(len(self._leaf_map(patched)), 1), 4),
            "patch_bytes": patch_bytes,
            "full_document_bytes": full_bytes,
            "bytes_saved_ratio": round(max(0.0, 1.0 - patch_bytes / max(full_bytes, 1)), 4),
        }

    def patch_and_export(self, prd: Dict[str, Any], operations: List[Dict[str, Any]],
                         out_dir: str,
                         validate: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None,
                         generated_at: str = "") -> Dict[str, Any]:
        patched, log = self.apply(prd, operations)
        gate = validate(patched) if validate else None
        gate_ok = bool(gate.get("ok")) if isinstance(gate, dict) else None
        report = {
            "schema": PATCH_SCHEMA,
            "generated_at": generated_at or _now_iso(),
            "rfc": "RFC 6902 (JSON Patch) / RFC 6901 (JSON Pointer)",
            "source_sha256": _sha256(_canonical(prd)),
            "patched_sha256": _sha256(_canonical(patched)),
            "operations": operations,
            "operation_log": log,
            "stats": self.stats(prd, patched, operations),
            "gate_after_patch": ({"ok": gate_ok,
                                  "passed_gates": gate.get("passed_gates"),
                                  "failed_checks": [c["msg"] for c in gate.get("checks", [])
                                                    if not c.get("ok")]}
                                 if isinstance(gate, dict) else None),
        }
        os.makedirs(out_dir, exist_ok=True)
        patched_path = os.path.join(out_dir, "prd_patched.json")
        diff_path = os.path.join(out_dir, "prd_patch.diff.json")
        _write_json(patched_path, patched)
        report["patch_sha256"] = _sha256(_canonical(report))
        _write_json(diff_path, report)
        return {
            # ok 与门禁结论绑定：补丁把 PRD 改坏时必须为 False（工件仍落盘供取证）
            "ok": gate_ok is not False,
            "applied": True,
            "layer": "L08",
            "engine": "PRDPatchEngine",
            "gate_ok": gate_ok,
            "out_dir": os.path.abspath(out_dir),
            "patched": patched,
            "patched_path": os.path.abspath(patched_path),
            "diff_path": os.path.abspath(diff_path),
            "stats": report["stats"],
            "gate_after_patch": report["gate_after_patch"],
            "patch_sha256": report["patch_sha256"],
        }


def _escape(token: str) -> str:
    return escape_token(token)


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _canonical(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _write_json(path: str, payload: Any) -> None:
    write_json_atomic(path, payload)
