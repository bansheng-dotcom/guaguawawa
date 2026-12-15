# -*- coding: utf-8 -*-
"""章节级判据：每节标题带数字、refs 可解释、图带来源与数据。

2026-12-15 从 `core/report/report_flow.py` 下沉到内核：
`core/quality_gate` 需要这套判据，但它不该为了跑判据去 import 整条报告产线
（`quality_gate ↔ report_flow` 曾是 4 个循环依赖之一）。判据放这里，
`report_flow` 只做同名门面转发，`quality_gate` 直接消费结果。
"""
from __future__ import annotations

import json
import os
import tempfile
from typing import Any, Dict, List, Optional

from core import runner

PRODUCER = "r01"


class FlowError(RuntimeError):
    """产线级失败：不渲染、不留半份报告。"""


def _call_r01(argv: List[str], timeout: int = 180) -> Dict[str, Any]:
    r = runner.invoke(PRODUCER, argv, timeout=timeout)
    if not isinstance(r.get("json"), dict):
        raise FlowError(f"R01 {argv[0]} 没有返回 JSON: "
                        f"{(r.get('stderr') or r.get('stdout') or '')[:300]}")
    return r["json"]


def _fill_reading_refs(draft: Dict[str, Any]) -> None:
    """合并稿常丢 per-item refs：校验前用本节 refs 兜底（不改变事实，只恢复可追溯性）。"""
    for s in draft.get("sections") or []:
        sec_refs = [str(x) for x in (s.get("refs") or [])]
        if not sec_refs:
            continue
        for r in (s.get("reading") or []):
            if isinstance(r, dict) and not r.get("refs"):
                r["refs"] = list(sec_refs)


def check_sections(draft: Dict[str, Any], pack: Dict[str, Any],
                   out_dir: Optional[str] = None) -> Dict[str, Any]:
    """章节级校验：每节标题带数字、refs 可解释、图带来源与数据。

    降级节（unavailable）**不参与数字校验**——它本来就没有数字；
    但它必须带 `why`（缺口原因），否则读者不知道缺什么。
    """
    _fill_reading_refs(draft)
    all_secs = list(draft.get("sections") or [])
    normal = [s for s in all_secs if not s.get("unavailable")]
    unavail = [s for s in all_secs if s.get("unavailable")]
    payload = {"draft": {**draft, "sections": normal}, "pack": pack}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                     encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
        tmp = f.name
    try:
        out = _call_r01(["interpret", "sections", "--input", tmp])
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    if unavail:
        # r01 的逐节结果在 checks[sections_valid].sections 里（顶层 sections 是计数）
        rows: List[Dict[str, Any]] = []
        for c in (out.get("checks") or []):
            if c.get("id") == "sections_valid":
                rows = c.setdefault("sections", [])
                break
        bad = 0
        for s in unavail:
            _why = str(s.get("why") or "").strip()
            ok = bool(_why)
            if not ok:
                bad += 1
            rows.append({
                "index": 0,
                "title": str(s.get("title") or ""),
                "ok": ok,
                "unavailable": True,
                "why": _why,
                "errors": ([] if ok else ["降级节缺 why（必须写缺口原因）"]),
            })
        out = {**out, "unavailable_sections": len(unavail),
               "unavailable_without_why": bad}
        # 节数要连降级节一起算：它们确实是报告里的节，只是没数字
        _total = len(normal) + len(unavail)
        _fixed = False
        for c in (out.get("checks") or []):
            if c.get("id") == "has_sections" and _total >= 3:
                c["ok"] = True
                c["msg"] = ("至少 3 节（含 %d 个降级节）" % len(unavail))
                _fixed = True
        if _fixed:
            # 旧错误消息要一起清掉，否则 ok 永远翻不过来
            out["errors"] = [e for e in (out.get("errors") or [])
                             if not str(e).startswith("has_sections")]
        if bad:
            out.setdefault("errors", []).append(
                "降级节缺 why：%d 节（必须写缺口原因）" % bad)
        out["ok"] = (all(c.get("ok") for c in (out.get("checks") or []))
                     and not (out.get("errors") or []))
    if out_dir:
        path = os.path.join(out_dir, "section_check.json")
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
    if not out.get("ok"):
        raise FlowError("章节校验未过，不渲染：" + "；".join((out.get("errors") or [])[:8]))
    return out
