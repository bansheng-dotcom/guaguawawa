# -*- coding: utf-8 -*-
"""R04 蛙挑刺：证据与结构的独立复核（确定性版）。"""
from __future__ import annotations

from typing import Any, Dict, List, Set

SCHEMA = "dsh.r04_signoff/v1"


def _reading_text(s: Dict[str, Any]) -> str:
    return " ".join(str(r.get("text") or "") for r in (s.get("reading") or [])
                    if isinstance(r, dict))


def review(claims: Dict[str, Any]) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []
    failed: List[str] = []

    def ck(cid: str, ok: bool, msg: str) -> None:
        checks.append({"id": cid, "ok": bool(ok), "msg": msg})
        if not ok:
            failed.append(f"{cid}: {msg}")

    sources = [s for s in (claims.get("sources") or []) if isinstance(s, dict)]
    numbers = [n for n in (claims.get("numbers") or []) if isinstance(n, dict)]
    sections = [s for s in (claims.get("sections") or []) if isinstance(s, dict)]
    src_by_file = {str(s.get("file") or ""): s for s in sources}
    num_by_id = {str(n.get("id") or ""): n for n in numbers}
    grades = {str(s.get("file") or ""): str(s.get("grade") or "").upper()
              for s in sources}

    # 1) 数字必须挂到已登记来源
    bad_num = [str(n.get("id")) for n in numbers
               if str(n.get("source_file") or "") not in src_by_file]
    ck("R04_numbers_bound", not bad_num,
       f"数字指向未登记来源：{bad_num[:6]}" if bad_num
       else f"{len(numbers)} 个数字全部挂到来源")

    # 2) 来源字段齐（url/date/quote 由 source_verify 判，这里判 grade）
    no_grade = [str(s.get("file")) for s in sources if not grades.get(str(s.get("file")))]
    ck("R04_source_grade", not no_grade,
       f"来源缺 grade：{no_grade[:6]}" if no_grade else "来源等级齐全")

    # 3) 每节：refs / 解读≥2 / 证伪 / 边界；降级节跳过
    bad_sec: List[str] = []
    for s in sections:
        if s.get("unavailable"):
            if not str(s.get("why") or "").strip():
                bad_sec.append(f"{s.get('title')}(缺 why)")
            continue
        title = str(s.get("title") or "未命名")
        refs = [str(r) for r in (s.get("refs") or [])]
        reads = [r for r in (s.get("reading") or [])
                 if isinstance(r, dict) and str(r.get("text") or "").strip()]
        if not refs:
            bad_sec.append(f"{title}(缺 refs)")
        if len(reads) < 2:
            bad_sec.append(f"{title}(解读<2)")
        if not str(s.get("falsifier") or "").strip():
            bad_sec.append(f"{title}(缺证伪)")
        if not str(s.get("boundary") or "").strip():
            bad_sec.append(f"{title}(缺边界)")
        # 本节只挂 D 级来源 → 不允许作为判断节
        sec_grades: Set[str] = set()
        for r in refs:
            n = num_by_id.get(r) or {}
            g = grades.get(str(n.get("source_file") or ""), "")
            if g:
                sec_grades.add(g)
        if sec_grades and sec_grades <= {"D"}:
            bad_sec.append(f"{title}(只有D级来源)")
    ck("R04_sections", not bad_sec,
       f"节不合格：{bad_sec[:6]}" if bad_sec else f"{len(sections)} 节结构齐全")

    # 4) 全报告至少一个 A/B 级来源
    ab = [s for s in sources if grades.get(str(s.get("file"))) in ("A", "B", "S")]
    ck("R04_ab_source", bool(ab),
       "全报告没有 A/B 级来源" if not ab else f"A/B 级来源 {len(ab)} 条")

    # 5) 冲突必须写清口径差
    bad_conf = [str(c.get("name") or "?") for c in (claims.get("conflicts") or [])
                if not str(c.get("reason") or "").strip()]
    ck("R04_conflicts", not bad_conf,
       f"冲突未写口径差：{bad_conf[:6]}" if bad_conf else "冲突口径已登记")

    # 6) 证伪条件必须带可观测阈值/方向（抽样判）
    weak = []
    for s in sections:
        if s.get("unavailable"):
            continue
        f = str(s.get("falsifier") or "")
        if not f:
            continue
        if not any(k in f for k in ("若", "如果", "一旦")) or not any(
                ch.isdigit() for ch in f):
            weak.append(str(s.get("title") or "未命名"))
    ck("R04_falsifier", not weak,
       f"证伪条件缺可观测阈值：{weak[:6]}" if weak else "证伪条件带阈值")

    score = round(100 * (len(checks) - len(failed)) / max(1, len(checks)), 1)
    return {"schema": SCHEMA, "role": "r04", "ok": not failed,
            "score": score, "checks": checks, "failed": failed}
