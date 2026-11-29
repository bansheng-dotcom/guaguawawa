# -*- coding: utf-8 -*-
"""L08 局部差量层 —— R20 薄适配器 → shared.engines.diff_patch_engine。

RFC 6902 JSON Patch + 监控/告警配置不变量复核。
保留原类名 R20DiffPatchEngine、原函数名 / 方法名 / 构造签名 / 返回结构；
diff / apply 收敛到 `DiffPatchCore`，SRE 不变量复核等领域方法留在本文件。
"""
from __future__ import annotations

import copy
import os
import sys
from typing import Any, Dict, List

from shared.engines.diff_patch_engine import (
    DiffPatchCore,
    escape_token,
    pointer_r20,
    unescape_token,
)

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROLE = os.path.dirname(_HERE)
_AGENTS = os.path.dirname(_ROLE)
for _p in (_HERE, _ROLE, _AGENTS):
    if _p not in sys.path:
        sys.path.insert(0, _p)


class PatchError(ValueError):
    """Patch 非法或应用失败。"""


def _escape(token: Any) -> str:
    return escape_token(token)


def _unescape(token: str) -> str:
    return unescape_token(token)


def _pointer(path: str) -> List[str]:
    return pointer_r20(path, PatchError)


class R20DiffPatchEngine(DiffPatchCore):
    """RFC 6902 差量热修 + SRE 配置不变量复核。"""

    ROLE = "r20-washouzhi-sre"
    ENGINE = "R20DiffPatchEngine"
    LAYER = "L08"
    DIFF_STYLE = "r20"
    APPLY_STYLE = "pointer_r20"
    STRATEGY = "rfc6902_sre"
    ERROR_CLASS = PatchError
    CAPABILITIES = [
        "RFC 6902 递归 diff (add/remove/replace + ~0/~1 指针转义)",
        "apply_patch 深拷贝无损应用 (test/remove/add/replace 语义)",
        "SRE 配置不变量复核 (严重度白名单/升级链单调/监控唯一/间隔下限)",
    ]

    # ------------------------------------------------------------------ #
    # diff
    # ------------------------------------------------------------------ #
    def diff(self, old: Any, new: Any, path: str = "") -> List[Dict[str, Any]]:
        return self._diff_r20(old, new, path)

    # ------------------------------------------------------------------ #
    # apply
    # ------------------------------------------------------------------ #
    def apply_patch(self, doc: Any, ops: List[Dict[str, Any]]) -> Any:
        return self._apply_r20(doc, ops)

    # ------------------------------------------------------------------ #
    # 不变量复核
    # ------------------------------------------------------------------ #
    def verify_invariants(self, doc: Any, kind: str = "alert") -> Dict[str, Any]:
        doc = doc or {}
        checks: List[Dict[str, Any]] = []
        if kind == "alert":
            sevs = {"critical", "warning", "info"}
            rules = doc.get("rules") or doc.get("alerts") or []
            bad = [r.get("id") for r in rules
                   if isinstance(r, dict) and str(r.get("severity", "")).lower() not in sevs]
            checks.append({"ok": not bad, "msg": f"严重度白名单违规={bad}",
                           "dim": "invariant.alert.severity"})
            chain = doc.get("escalation") or []
            levels = [x.get("level") for x in chain if isinstance(x, dict)]
            mono = all(isinstance(x, int) for x in levels) and all(
                levels[i] < levels[i + 1] for i in range(len(levels) - 1))
            checks.append({"ok": mono, "msg": f"升级链单调递增 levels={levels}",
                           "dim": "invariant.alert.escalation"})
        else:
            monitors = doc.get("monitors") or []
            ids = [m.get("id") for m in monitors if isinstance(m, dict)]
            checks.append({"ok": len(ids) == len(set(ids)), "msg": f"监控 ID 唯一 ids={ids}",
                           "dim": "invariant.monitor.unique"})
            bad_interval = [m.get("id") for m in monitors
                            if isinstance(m, dict) and int(m.get("interval_seconds", 60) or 0) < 10]
            checks.append({"ok": not bad_interval, "msg": f"探测间隔 >= 10s 违规={bad_interval}",
                           "dim": "invariant.monitor.interval"})
        return {"ok": all(c["ok"] for c in checks), "checks": checks, "kind": kind}

    # ------------------------------------------------------------------ #
    # 端到端
    # ------------------------------------------------------------------ #
    def patch_with_recheck(self, old: Any, new: Any, kind: str = "alert") -> Dict[str, Any]:
        patch = self.diff(old, new)
        applied = self.apply_patch(old, patch)
        before = self.verify_invariants(old, kind)
        after = self.verify_invariants(applied, kind)
        return {
            "ok": bool(applied == new and after["ok"]),
            "engine": self.ENGINE, "layer": self.LAYER,
            "kind": kind, "patch": patch, "op_count": len(patch),
            "applied_equals_new": applied == new,
            "applied": applied,
            "invariants_before": before, "invariants_after": after,
            "capabilities": list(self.CAPABILITIES),
        }

    def demo(self) -> Dict[str, Any]:
        old = {"monitors": [{"id": "mon-pay-01", "interval_seconds": 60},
                            {"id": "mon-order-01", "interval_seconds": 30}],
               "rules": [{"id": "r1", "severity": "critical", "threshold": 0.95},
                         {"id": "r2", "severity": "warning", "threshold": 0.90}],
               "escalation": [{"level": 1, "to": "值班"}, {"level": 2, "to": "R20"},
                              {"level": 3, "to": "R01"}]}
        new = copy.deepcopy(old)
        new["rules"][0]["threshold"] = 0.98
        new["monitors"].append({"id": "mon-db-01", "interval_seconds": 15})
        out = self.patch_with_recheck(old, new, "alert")
        out["monitor_invariants"] = self.verify_invariants(new, "monitor")
        out["ok"] = out["ok"] and out["monitor_invariants"]["ok"]
        return out


def main(argv=None) -> int:
    import argparse
    import json
    ap = argparse.ArgumentParser(description="R20 L08 RFC6902 差量热修")
    ap.add_argument("--base", default=None)
    ap.add_argument("--new", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    eng = R20DiffPatchEngine()
    if args.base and args.new:
        with open(args.base, encoding="utf-8-sig") as f:
            old = json.load(f)
        with open(args.new, encoding="utf-8-sig") as f:
            new = json.load(f)
        out = eng.patch_with_recheck(old, new)
    else:
        out = eng.demo()
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps({"ok": out["ok"], "ops": out["op_count"],
                      "engine": eng.ENGINE}, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
