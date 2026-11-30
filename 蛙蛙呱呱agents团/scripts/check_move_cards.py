# -*- coding: utf-8 -*-
"""校验 Move 卡（2026-11-30 起为「触发索引」）。

为什么改：Move 卡曾同时写「书摘 + 步骤 + 输出模板」，与
`knowledge/<域>/methods` 形成两套知识，措辞与判据会漂移。
现在 Move 卡只回答一件事：**什么时候该想起这个方法**；正文一律指向方法库。

拦六类问题（任一出现即 FAIL）：
1. schema 不是 `dsh.move_index/v2`（旧卡片须先迁移）；
2. 缺来源（书名/作者/年份/概念）——不知道从哪学的，就不是学习；
3. trigger 缺 decision / data_shape / min_evidence——索引不能触发就没意义；
4. knowledge_ref 为空，或指向的文件不存在、不是 `knowledge/<域>/methods/*.md`；
5. id 重复或不符合 M-<域>-<序号>；owner 不是 r01—r20；
6. 仍内联 procedure / output_claim / acceptance 等正文——两套知识并存会漂移。

用法：
    python scripts/check_move_cards.py
    python scripts/check_move_cards.py --json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
MOVES = ROOT / "knowledge" / "moves"

ID_RE = re.compile(r"^M-[A-Z]{3}-\d{3}$")
VER_RE = re.compile(r"^\d+\.\d+$")
OWNER_RE = re.compile(r"^r\d{2}$")
DOMAINS = {"problem_solving", "causal", "statistics", "strategy", "marketing",
           "retail", "supply_chain", "systems", "communication"}
STATUS = {"draft", "active", "retired"}
REQUIRED = ("id", "name", "version", "status", "domain", "source", "trigger",
            "knowledge_ref", "owner", "last_reviewed")
#: 已迁到方法库的正文；出现在卡片里说明迁移没做完
LEGACY_BODY = ("procedure", "output_claim", "counterexample", "failure_mode",
               "landing", "acceptance", "inputs")


def check_one(p: Path) -> Dict[str, Any]:
    errs: List[str] = []
    try:
        d = json.loads(p.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        return {"file": p.name, "ok": False, "errors": [f"JSON 解析失败: {e}"]}

    if d.get("schema") != "dsh.move_index/v2":
        errs.append(f"schema 非法: {d.get('schema')}（应为 dsh.move_index/v2）")
    for k in REQUIRED:
        if not d.get(k):
            errs.append(f"缺字段 {k}")
    if errs:
        return {"file": p.name, "ok": False, "errors": errs}

    if not ID_RE.match(str(d["id"])):
        errs.append(f"id 不合规: {d['id']}")
    if not VER_RE.match(str(d["version"])):
        errs.append(f"version 不合规: {d['version']}")
    if d.get("status") not in STATUS:
        errs.append(f"status 非法: {d.get('status')}")
    if d.get("domain") not in DOMAINS:
        errs.append(f"domain 非法: {d.get('domain')}")
    if not OWNER_RE.match(str(d.get("owner") or "")):
        errs.append(f"owner 不合规: {d.get('owner')}")

    src = d.get("source") or {}
    for k in ("book", "author", "concept"):
        if not str(src.get(k) or "").strip():
            errs.append(f"source.{k} 为空")
    if not isinstance(src.get("year"), int) or not (1900 <= src["year"] <= 2100):
        errs.append("source.year 不是合理年份")

    trig = d.get("trigger") or {}
    if not trig.get("decision") or not trig.get("data_shape"):
        errs.append("trigger 缺 decision 或 data_shape")
    if not str(trig.get("min_evidence") or "").strip():
        errs.append("trigger.min_evidence 为空")

    refs = d.get("knowledge_ref") or []
    if not isinstance(refs, list) or not refs:
        errs.append("knowledge_ref 为空（索引必须指向方法库）")
    for r in refs:
        rp = ROOT / "knowledge" / str(r)
        parts = Path(str(r)).parts
        if len(parts) < 3 or parts[1] != "methods" or not parts[-1].endswith(".md"):
            errs.append(f"knowledge_ref 不是 knowledge/<域>/methods/*.md: {r}")
        elif not rp.is_file():
            errs.append(f"knowledge_ref 文件不存在: knowledge/{r}")

    for k in LEGACY_BODY:
        if k in d:
            errs.append(f"仍内联 {k}：正文请迁到方法库，卡片只留触发")
    return {"file": p.name, "id": d.get("id"), "name": d.get("name"),
            "status": d.get("status"), "refs": len(refs) if isinstance(refs, list) else 0,
            "ok": not errs, "errors": errs}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="check_move_cards")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    files = sorted(MOVES.glob("M-*.json"))
    if not files:
        print(f"没有 move 卡片：{MOVES}")
        return 2
    results = [check_one(p) for p in files]
    ids: Dict[str, str] = {}
    for r in results:
        i = r.get("id")
        if i:
            if i in ids:
                r["ok"] = False
                r["errors"].append(f"id 与 {ids[i]} 重复")
            ids[i] = r["file"]
    bad = [r for r in results if not r["ok"]]
    if a.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            mark = "PASS" if r["ok"] else "FAIL"
            print(f"{mark}  {r['file']:<16} {r.get('status', '-'):<7} "
                  f"{r.get('name', '')}  refs={r.get('refs', 0)}")
            for e in r["errors"]:
                print(f"      - {e}")
        print(f"\n{len(results) - len(bad)}/{len(results)} PASS；"
              f"active {sum(1 for r in results if r.get('status') == 'active')} 张")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
