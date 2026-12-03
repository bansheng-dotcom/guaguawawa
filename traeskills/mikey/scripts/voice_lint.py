# -*- coding: utf-8 -*-
"""Lint skill answers for compliance voice: meta language, lists, headings, length."""
import argparse
import re
from pathlib import Path

META = ["RD1","RD2","RD3","RD4","RD5","判据","gate","required_action","boundary_misuse","前置检查","命中","未命中","教学池","G0"]
ENUM = ["第一，","第二，","第三，","首先","其次","最后，","一是","二是","三是"]


def lint(text):
    reasons = []
    stripped = text.strip()
    if len(stripped) > 220:
        reasons.append(f"too_long:{len(stripped)}")
    lines = stripped.splitlines()
    if any(re.match(r"^\s*#{1,6}\s", l) for l in lines):
        reasons.append("heading")
    if any(re.match(r"^\s*[-*+]\s", l) for l in lines):
        reasons.append("bullet_list")
    if any(re.match(r"^\s*\d+[.)、]\s", l) for l in lines):
        reasons.append("numbered_list")
    if "|" in stripped and stripped.count("|") >= 4:
        reasons.append("table")
    for m in META:
        if m.lower() in stripped.lower():
            reasons.append("meta:" + m)
    for e in ENUM:
        if e in stripped:
            reasons.append("enum:" + e)
    paras = [p for p in re.split(r"\n\s*\n", stripped) if p.strip()]
    if len(paras) > 4:
        reasons.append(f"too_many_paragraphs:{len(paras)}")
    return reasons


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    text = Path(args.file).read_text(encoding="utf-8-sig")
    # split answers by a simple marker "### "
    parts = re.split(r"(?m)^###\s*", text)
    rows = []
    if len(parts) > 1:
        for p in parts[1:]:
            title, _, body = p.partition("\n")
            rows.append((title.strip(), body.strip(), lint(body)))
    else:
        rows.append(("answer", text.strip(), lint(text)))
    lines = ["# Voice lint report", "", "| case | chars | result | reasons |", "|---|---:|---|---|"]
    for title, body, reasons in rows:
        lines.append(f"| {title} | {len(body)} | {'PASS' if not reasons else 'FAIL'} | {', '.join(reasons) or '-'} |")
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    for title, body, reasons in rows:
        print(title, "PASS" if not reasons else "FAIL", ",".join(reasons), len(body))


if __name__ == "__main__":
    main()
