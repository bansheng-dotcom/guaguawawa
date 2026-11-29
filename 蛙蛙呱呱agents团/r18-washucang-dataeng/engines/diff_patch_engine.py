# -*- coding: utf-8 -*-
"""L08 局部差量层 —— R18 薄适配器 → shared.engines.diff_patch_engine。

RFC 6902 JSON Patch + 增量门禁影响面重算。
保留原类名 DataEngDiffPatchEngine、原方法名 / 构造签名 / 返回结构；指针六算子
与差量生成收敛到 `DiffPatchCore`，门禁映射等角色语义保留在本文件。
"""
from __future__ import annotations

import copy
import json
import os
from typing import Any, Dict, List, Tuple

from shared.engines.diff_patch_engine import (
    DiffPatchCore,
    add_r18,
    escape_token,
    get_r18,
    index_r18,
    remove_r18,
    replace_r18,
    resolve_r18,
    tokens_r18,
)

# 指针前缀 → 受影响门禁（保守原则：未命中即全量重验）
_GATE_RULES: List[Tuple[str, List[str], str]] = [
    ("/streams", ["G2", "G6"], "流/同步口径变更影响连接与增量门禁"),
    ("/sync_mode", ["G2", "G6"], "同步模式变更影响连接与增量门禁"),
    ("/connection_id", ["G2"], "连接标识变更影响连接门禁"),
    ("/source_connector", ["G2"], "来源连接器变更影响连接门禁"),
    ("/destination_connector", ["G2"], "目的地连接器变更影响连接门禁"),
    ("/watermark_field", ["G6"], "水位字段变更影响增量门禁"),
    ("/idempotency_key", ["G6"], "幂等键变更影响增量门禁"),
    ("/partition", ["G6"], "分区口径变更影响增量门禁"),
    ("/mode", ["G6"], "增量模式变更影响增量门禁"),
    ("/materialized", ["G3"], "物化方式变更影响转换门禁"),
    ("/model_name", ["G3"], "模型名变更影响转换门禁"),
    ("/depends_on", ["G3"], "依赖变更影响转换门禁"),
    ("/tasks", ["G1"], "任务集合变更影响结构门禁"),
    ("/edges", ["G1"], "依赖边变更影响结构门禁"),
    ("/dag_id", ["G1"], "DAG 标识变更影响结构门禁"),
    ("/quality", ["G4", "G5"], "质量口径变更影响质量与新鲜度门禁"),
    ("/null_ratio", ["G4"], "空值口径变更影响质量门禁"),
    ("/dup_ratio", ["G4"], "重复口径变更影响质量门禁"),
    ("/row_count", ["G4"], "行数口径变更影响质量门禁"),
    ("/age_hours", ["G5"], "新鲜度口径变更影响新鲜度门禁"),
    ("/loaded_at", ["G5"], "加载时点变更影响新鲜度门禁"),
    ("/owner", ["G7"], "owner 变更影响目录门禁"),
    ("/fields", ["G7"], "字段结构变更影响目录门禁"),
    ("/tables", ["G7"], "血缘表集合变更影响目录门禁"),
    ("/lineage", ["G7"], "血缘变更影响目录门禁"),
    ("/handoff", ["G8"], "交接声明变更影响发布门禁"),
    ("/dri", ["G8"], "DRI 变更影响发布门禁"),
    ("/bundle", ["G8"], "伴生工件变更影响发布门禁"),
]
# 纯元数据指针：不影响任何门禁，可直接复用旧结果
_METADATA_PREFIXES = ("/total_effort_h", "/total_man_days", "/critical_path",
                      "/critical_path_h", "/meta", "/exported_at", "/narrative",
                      "/recommended_id", "/scenario", "/warnings", "/parallel_levels")
_ALL_GATES = ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"]


def _tokens(pointer: str) -> List[str]:
    return tokens_r18(pointer)


def _resolve(doc: Any, pointer: str) -> Tuple[Any, str]:
    return resolve_r18(doc, pointer)


def _index(token: str, seq: List[Any], pointer: str) -> int:
    return index_r18(token, seq, pointer)


class DataEngDiffPatchEngine(DiffPatchCore):
    """L08 RFC 6902 差量引擎 + 增量门禁影响面重算。"""

    ROLE = "r18-washucang-dataeng"
    ENGINE = "DataEngDiffPatchEngine"
    DIFF_STYLE = "r18"
    APPLY_STYLE = "pointer_r18"
    STRATEGY = "rfc6902_gate_plan"

    # ------------------------------------------------------------------ #
    # 六算子
    # ------------------------------------------------------------------ #
    def apply_patch(self, document: Any, patch: List[Dict[str, Any]]) -> Any:
        return self._apply_r18(document, patch)

    def _get(self, doc: Any, pointer: str) -> Any:
        return get_r18(doc, pointer)

    def _require(self, doc: Any, pointer: str) -> None:
        get_r18(doc, pointer)

    def _add(self, doc: Any, pointer: str, value: Any) -> Any:
        return add_r18(doc, pointer, value)

    def _replace(self, doc: Any, pointer: str, value: Any) -> Any:
        return replace_r18(doc, pointer, value)

    def _remove(self, doc: Any, pointer: str) -> Any:
        return remove_r18(doc, pointer)

    # ------------------------------------------------------------------ #
    # 差量生成
    # ------------------------------------------------------------------ #
    def create_patch(self, old: Any, new: Any, pointer: str = "") -> List[Dict[str, Any]]:
        return self._diff_r18(old, new, pointer)

    # ------------------------------------------------------------------ #
    # 增量门禁影响面
    # ------------------------------------------------------------------ #
    def plan_incremental_revalidation(self, patch: List[Dict[str, Any]]) -> Dict[str, Any]:
        affected: Dict[str, str] = {}
        metadata_only = True
        unknown: List[str] = []
        for op in patch:
            path = op.get("path") or ""
            if any(path == p or path.startswith(p + "/") for p in _METADATA_PREFIXES):
                continue
            metadata_only = False
            matched = False
            for prefix, gates, reason in _GATE_RULES:
                if path == prefix or path.startswith(prefix + "/"):
                    for g in gates:
                        affected.setdefault(g, reason)
                    matched = True
                    break
            if not matched:
                unknown.append(path)
        if metadata_only and patch:
            return {
                "ok": True,
                "affected_gates": [],
                "reuse_gates": list(_ALL_GATES),
                "requires_full_revalidation": False,
                "unknown_pointers": [],
                "reason": "仅元数据变更（工时/叙述/导出时间），8 维门禁结果可全部复用",
            }
        if unknown:
            return {
                "ok": True,
                "affected_gates": list(_ALL_GATES),
                "reuse_gates": [],
                "requires_full_revalidation": True,
                "unknown_pointers": unknown,
                "reason": f"存在未登记指针 {unknown}，按保守原则全量重验",
            }
        affected_list = sorted(affected)
        return {
            "ok": True,
            "affected_gates": affected_list,
            "reuse_gates": [g for g in _ALL_GATES if g not in affected],
            "requires_full_revalidation": False,
            "unknown_pointers": [],
            "reasons": {g: affected[g] for g in affected_list},
            "reason": "按指针前缀精确映射受影响门禁",
        }

    # ------------------------------------------------------------------ #
    # 一次完成
    # ------------------------------------------------------------------ #
    def apply_and_plan(self, base: Any,
                       patch: List[Dict[str, Any]]) -> Dict[str, Any]:
        patched = self.apply_patch(base, patch)
        plan = self.plan_incremental_revalidation(patch)
        return {"ok": True, "patched": patched, "patch": patch,
                "plan": plan, "op_count": len(patch),
                "pointers": [op.get("path") for op in patch]}


def _escape(token: str) -> str:
    return escape_token(token)


# --------------------------------------------------------------------------- #
# CLI：python -m engines.diff_patch_engine --base x.json --out ...
# --------------------------------------------------------------------------- #
def _cli(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="R18 L08 RFC 6902 差量引擎")
    ap.add_argument("--base", required=True, help="基线 JSON")
    ap.add_argument("--patch", default="", help="补丁 JSON（缺省则演示自动生成）")
    ap.add_argument("--out", default="", help="结果 JSON 输出路径")
    args = ap.parse_args(argv)

    with open(args.base, encoding="utf-8") as f:
        base = json.load(f)
    engine = DataEngDiffPatchEngine()
    if args.patch:
        with open(args.patch, encoding="utf-8") as f:
            patch = json.load(f)
    else:
        # 演示：微调工时 + 改一条依赖原因（元数据 + 结构各一条），验证精确影响面
        target = copy.deepcopy(base)
        if "total_effort_h" in target:
            target["total_effort_h"] = round(float(target["total_effort_h"]) + 1.0, 2)
        if isinstance(target.get("edges"), list) and target["edges"]:
            target["edges"][0]["reason"] = "源表画像决定建模口径（已精确到字段级）"
        target.setdefault("meta", {})["patched_by"] = "engines.diff_patch_engine"
        patch = engine.create_patch(base, target)

    result = engine.apply_and_plan(base, patch)
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
    print("__AGENT_RESULT__ " + json.dumps(
        {"ok": result["ok"], "op_count": result["op_count"],
         "affected_gates": result["plan"]["affected_gates"],
         "reuse_gates": result["plan"]["reuse_gates"],
         "requires_full_revalidation": result["plan"]["requires_full_revalidation"],
         "out": args.out}, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(_cli())
