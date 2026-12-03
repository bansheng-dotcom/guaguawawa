# -*- coding: utf-8 -*-
"""Check character n-gram overlap between held-out questions and decision cards.

Usage:
  python ngram_overlap.py --expected evals/heldout-F-expected-2026-12-01.json \
      --cards references/cards --out-json evals/heldout-F-ngram-overlap-2026-12-01.json \
      --out-md evals/heldout-F-ngram-overlap-2026-12-01.md --n 4
"""
import argparse
import json
import math
import re
import statistics
from pathlib import Path


def normalize(text: str) -> str:
    text = text.lower()
    # keep Chinese, latin letters, digits; drop punctuation/whitespace
    return re.sub(r"[^\u4e00-\u9fffa-z0-9]+", "", text)


def ngrams(text: str, n: int):
    text = normalize(text)
    if len(text) < n:
        return set()
    return {text[i:i + n] for i in range(len(text) - n + 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--expected", required=True)
    ap.add_argument("--cards", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--out-md", required=True)
    ap.add_argument("--n", type=int, default=4)
    args = ap.parse_args()

    data = json.loads(Path(args.expected).read_text(encoding="utf-8"))
    cases = data["cases"]

    card_dir = Path(args.cards)
    cards = []
    for p in sorted(card_dir.glob("*.md")):
        if p.name.lower() in {"index.md", "readme.md"}:
            continue
        text = p.read_text(encoding="utf-8")
        text = re.sub(r"^---.*?---", "", text, flags=re.S)
        cards.append((p.stem, ngrams(text, args.n)))

    rows = []
    for c in cases:
        qtext = " ".join(
            [c.get("scene", "")]
            + [t.get("her", "") + " " + t.get("context", "") for t in c.get("turns", [])]
        )
        qg = ngrams(qtext, args.n)
        best_containment = 0.0
        best_jaccard = 0.0
        best_card = ""
        for name, cg in cards:
            if not qg or not cg:
                continue
            inter = len(qg & cg)
            if inter == 0:
                continue
            containment = inter / len(qg)
            jaccard = inter / len(qg | cg)
            if containment > best_containment:
                best_containment = containment
                best_card = name
            if jaccard > best_jaccard:
                best_jaccard = jaccard
        rows.append({
            "id": c["id"],
            "title": c.get("title", ""),
            "source": c.get("source", ""),
            "max_containment": round(best_containment, 4),
            "max_jaccard": round(best_jaccard, 4),
            "top_card": best_card,
            "flag": "high" if best_containment >= 0.50 else ("watch" if best_containment >= 0.30 else "ok")
        })

    vals = [r["max_containment"] for r in rows]
    summary = {
        "n": args.n,
        "cases": len(rows),
        "cards": len(cards),
        "mean_max_containment": round(statistics.mean(vals), 4) if vals else 0,
        "median_max_containment": round(statistics.median(vals), 4) if vals else 0,
        "max_containment": round(max(vals), 4) if vals else 0,
        "count_ge_030": sum(1 for v in vals if v >= 0.30),
        "count_ge_050": sum(1 for v in vals if v >= 0.50),
        "note": "containment = question n-grams also present in a card / question n-grams; 4-gram, punctuation removed."
    }

    out = {"summary": summary, "rows": rows}
    Path(args.out_json).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = []
    lines.append("# Held-out F 与卡片 n-gram 重叠检查")
    lines.append("")
    lines.append(f"- n = {summary['n']}（字符 n-gram）")
    lines.append(f"- 题目数：{summary['cases']}；卡片数：{summary['cards']}")
    lines.append(f"- 平均最大 containment：{summary['mean_max_containment']:.4f}")
    lines.append(f"- 中位数最大 containment：{summary['median_max_containment']:.4f}")
    lines.append(f"- 单题最高 containment：{summary['max_containment']:.4f}")
    lines.append(f"- containment ≥ 0.30：{summary['count_ge_030']} 题；≥ 0.50：{summary['count_ge_050']} 题")
    lines.append("")
    lines.append("> containment 越高，说明题目用词越接近某张卡；≥0.50 视为高污染，0.30–0.50 观察，<0.30 视为低。")
    lines.append("")
    lines.append("| 题号 | 最高 containment | 最高 Jaccard | 最接近的卡 | 标记 |")
    lines.append("|---|---:|---:|---|---|")
    for r in sorted(rows, key=lambda x: x["max_containment"], reverse=True):
        lines.append(f"| {r['id']} | {r['max_containment']:.4f} | {r['max_jaccard']:.4f} | {r['top_card']} | {r['flag']} |")
    Path(args.out_md).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
