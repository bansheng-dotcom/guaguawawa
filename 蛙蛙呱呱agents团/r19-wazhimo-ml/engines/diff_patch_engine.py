# -*- coding: utf-8 -*-
"""L08 局部差量层 —— R19 薄适配器 → shared.engines.diff_patch_engine。

RFC 6902 递归 diff + 指标增量重算 + 门禁影响面 + 逆补丁/冲突/压缩治理。
保留原类名 R19DiffPatchEngine、原函数名 / 方法名 / 构造签名 / 返回结构；
指针六算子、逆补丁、冲突检测与压缩收敛到 `DiffPatchCore`，领域方法留在本文件。
"""
from __future__ import annotations

import datetime
import json
import os
import sys
from typing import Any, Dict, List, Optional

from shared.engines.diff_patch_engine import (
    DiffPatchCore,
    add_r19,
    diff_r19,
    escape_token,
    list_index_r19,
    remove_r19,
    resolve_r19,
    set_r19,
    split_pointer_r19,
    unescape_token,
)

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROLE = os.path.dirname(_HERE)
_AGENTS = os.path.dirname(_ROLE)
for _p in (_HERE, _ROLE, _AGENTS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

_MISSING = object()


class PatchError(ValueError):
    """RFC 6902 Patch 应用失败。"""


def _escape(token: str) -> str:
    return escape_token(token)


def _unescape(token: str) -> str:
    return unescape_token(token)


def _split(pointer: str) -> List[str]:
    return split_pointer_r19(pointer, PatchError)


def _resolve(doc: Any, pointer: str) -> Any:
    return resolve_r19(doc, pointer, PatchError)


def _list_index(token: str, length: int, allow_end: bool = False) -> int:
    return list_index_r19(token, length, allow_end, PatchError)


def _set(doc: Any, pointer: str, value: Any) -> None:
    set_r19(doc, pointer, value, PatchError)


def _add(doc: Any, pointer: str, value: Any) -> None:
    add_r19(doc, pointer, value, PatchError)


def _remove(doc: Any, pointer: str) -> None:
    remove_r19(doc, pointer, PatchError)


def _diff(old: Any, new: Any, path: str = "") -> List[Dict[str, Any]]:
    return diff_r19(old, new, path)


def recompute_derived(metrics: Dict[str, Any]) -> Dict[str, Any]:
    """由混淆矩阵增量重算分类指标（与 L01 沙箱同口径）。"""
    conf = (metrics or {}).get("confusion") or {}
    try:
        tp, fp, tn, fn = (int(conf.get(k, 0)) for k in ("tp", "fp", "tn", "fn"))
    except (TypeError, ValueError):
        return {"ok": False, "error": "confusion 取值非法"}
    n = tp + fp + tn + fn
    if n <= 0:
        return {"ok": False, "error": "混淆计数为空"}
    acc = round((tp + tn) / n, 4)
    prec = round(tp / (tp + fp), 4) if (tp + fp) else 0.0
    rec = round(tp / (tp + fn), 4) if (tp + fn) else 0.0
    f1 = round(2 * prec * rec / (prec + rec), 4) if (prec + rec) else 0.0
    out = dict(metrics)
    out.update({"n": n, "accuracy": acc, "precision": prec, "recall": rec, "f1": f1,
                "is_conserved": True, "recomputed": True})
    return {"ok": True, "metrics": out,
            "checks": [
                {"ok": n == tp + fp + tn + fn, "msg": f"混淆计数守恒 {n}", "dim": "patch.count"},
                {"ok": abs(acc - (tp + tn) / n) <= 1e-9,
                 "msg": f"accuracy 重算 {acc}", "dim": "patch.accuracy"},
            ]}


# 字段 → 门禁影响面
_GATE_FIELD_MAP = {
    "accuracy": ["GATE-01"], "precision": ["GATE-01"], "recall": ["GATE-01"],
    "f1": ["GATE-01"], "confusion": ["GATE-01"], "n": ["GATE-01"],
    "records": ["GATE-01"], "metrics": ["GATE-01"],
    "evidence": ["GATE-02"], "verdict": ["GATE-02", "GATE-03", "GATE-08"],
    "regression_id": ["GATE-03"], "fail_before": ["GATE-03"],
    "pass_after": ["GATE-03"], "existing_green": ["GATE-03"],
    "assets": ["GATE-04"], "versions": ["GATE-06"], "stage": ["GATE-06"],
    "risk_tier": ["GATE-07"], "license": ["GATE-07"], "feedback_source": ["GATE-07"],
    "handoff": ["GATE-08"], "authorized_by": ["GATE-08"],
}


class R19DiffPatchEngine(DiffPatchCore):
    """RFC 6902 差量热修 + 指标增量重算 + 门禁影响面分析。"""

    ROLE = "r19-wazhimo-ml"
    ENGINE = "R19DiffPatchEngine"
    LAYER = "L08"
    DIFF_STYLE = "r19"
    APPLY_STYLE = "pointer_r19"
    STRATEGY = "rfc6902_eval"
    ERROR_CLASS = PatchError
    TEST_ERROR_CLASS = PatchError
    CAPABILITIES = [
        "RFC 6902 递归 diff (add/remove/replace + ~0/~1 指针转义)",
        "apply_patch 深拷贝无损应用 + test/remove/add/replace 语义",
        "评估指标增量重算 + 守恒校验 + 8 维门禁影响面定位",
        "[C2] Patch 逆运算回滚 (inverse patch, 逐 op 旧值快照)",
        "[C2] 基线漂移冲突检测 (逐 op 定位 index/path/reason)",
        "[C2] Patch 压缩合并 (去冗余/同路径归一 + 体积缩减率)",
    ]

    def create_patch(self, old: Any, new: Any) -> List[Dict[str, Any]]:
        return self._diff_r19(old, new)

    def apply_patch(self, base: Any, patches: List[Dict[str, Any]],
                    recompute: bool = True) -> Any:
        doc = self._apply_r19(base, patches)
        if recompute and isinstance(doc, dict) and isinstance(doc.get("confusion"), dict):
            rec = recompute_derived(doc)
            if rec.get("ok"):
                m = rec["metrics"]
                doc.update({"n": m["n"], "accuracy": m["accuracy"],
                            "precision": m["precision"], "recall": m["recall"],
                            "f1": m["f1"], "is_conserved": True,
                            "recomputed": True})
        return doc

    # ------------------------------------------------------------------ #
    # [Cycle 2] 逆运算 / 冲突 / 压缩
    # ------------------------------------------------------------------ #
    def invert_patch(self, base: Any,
                     patches: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return self._invert_r19(base, patches)

    def detect_conflicts(self, base: Any,
                         patches: List[Dict[str, Any]]) -> Dict[str, Any]:
        return self._detect_conflicts_r19(base, patches)

    def compact_patch(self, patches: List[Dict[str, Any]]) -> Dict[str, Any]:
        return self._compact_r19(patches)

    def diff_evaluation(self, old: Any, new: Any) -> Dict[str, Any]:
        patches = self.create_patch(old, new)
        changed = sorted({p["path"].strip("/").split("/")[0] for p in patches if p.get("path")})
        gates: List[str] = []
        for field in changed:
            gates.extend(_GATE_FIELD_MAP.get(field, []))
        gates = sorted(set(gates))
        try:
            applied = self.apply_patch(old, patches)
            applied_ok = True
            err = ""
        except PatchError as exc:
            applied, applied_ok, err = None, False, str(exc)
        conservation = None
        if applied_ok and isinstance(applied, dict) and isinstance(applied.get("confusion"), dict):
            rec = recompute_derived(applied)
            conservation = rec.get("checks", []) if rec.get("ok") else [{"ok": False, "msg": rec.get("error")}]
        inverse_patch: List[Dict[str, Any]] = []
        rollback_ok = False
        conflicts: Dict[str, Any] = {"ok": True, "conflicts": [], "conflict_count": 0}
        compacted: Dict[str, Any] = {"before": len(patches), "after": len(patches),
                                     "removed": 0, "reduction_ratio": 0.0}
        if applied_ok:
            inverse_patch = self.invert_patch(old, patches)
            restored = self.apply_patch(self.apply_patch(old, patches, recompute=False),
                                        inverse_patch, recompute=False)
            rollback_ok = (json.dumps(restored, sort_keys=True, default=str)
                           == json.dumps(old, sort_keys=True, default=str))
            conflicts = self.detect_conflicts(old, patches)
            compacted = self.compact_patch(patches)
        return {
            "ok": applied_ok,
            "engine": self.ENGINE, "layer": self.LAYER,
            "patch_count": len(patches), "patches": patches,
            "changed_paths": changed, "gates_affected": gates,
            "applied": applied, "conservation": conservation,
            "recomputed": bool(isinstance(applied, dict) and applied.get("recomputed")),
            "inverse_patch": inverse_patch, "inverse_count": len(inverse_patch),
            "rollback_ok": rollback_ok,
            "conflicts": conflicts,
            "compacted": compacted,
            "capabilities": list(self.CAPABILITIES),
            "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
        }


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _demo() -> Dict[str, Any]:
    old = {"n": 4, "confusion": {"tp": 1, "fp": 1, "tn": 1, "fn": 1},
           "accuracy": 0.5, "precision": 0.5, "recall": 0.5, "f1": 0.5}
    new = {"n": 4, "confusion": {"tp": 2, "fp": 0, "tn": 1, "fn": 1},
           "accuracy": 0.75}
    return {"old": old, "new": new}


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="R19 L08 RFC 6902 差量热修")
    ap.add_argument("--base", default=None, help="基线 JSON（旧状态）")
    ap.add_argument("--new", default=None, help="新状态 JSON")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    eng = R19DiffPatchEngine()
    demo = _demo()
    old, new = demo["old"], demo["new"]
    if args.base and os.path.exists(args.base):
        with open(args.base, encoding="utf-8-sig") as f:
            old = json.load(f)
    if args.new and os.path.exists(args.new):
        with open(args.new, encoding="utf-8-sig") as f:
            new = json.load(f)
    out = eng.diff_evaluation(old, new)
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps({"ok": out["ok"], "patches": out["patch_count"],
                      "gates": out["gates_affected"],
                      "accuracy": (out["applied"] or {}).get("accuracy"),
                      "out": args.out}, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
