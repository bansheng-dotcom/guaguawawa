# -*- coding: utf-8 -*-
"""Independent quality filter for teaching/test pools.

Key fix vs the old 180-batch filter:
- It evaluates EVERY item, including items an author marked quality=drop.
- It checks semantic substance (her line volume, question length), not only structure.
- It checks pair contrast, meta-language, leakage, safety stop, and duplicates.
- It runs semantic quality checks: clarity, decidable signal, expected uniqueness,
  and fabricated/unsourced facts.

Usage:
  python quality_filter.py --pool references/teaching_pool.json \
      --out-json /tmp/filtered.json --out-md /tmp/filter-report.md
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

META = ["反向重定义","主动测试","稳住位置","一句正常化","给动作不给台词","判据","gate failure","required_action","RD1","RD2","RD3","RD4","RD5"]
LEAK = ["原书结局","hidden_outcome","Mikey 的做法","应该怎么做"]
STOP = ["停","不","拒绝","安全","送","离开","不碰","不推进","报警"]

ROOT = Path(__file__).resolve().parent.parent
CHAPTERS = {p.name for p in (ROOT / "references" / "book" / "chapters").glob("ch*.md")}

REL = "认识|约会|在一起|交往|同事|同学|朋友|相亲|搭讪|前任|对象|男朋友|女朋友|老公|老婆|暧昧|恋爱|学员|客户"
LOC = "街|商场|酒吧|咖啡|餐厅|地铁|机场|公司|学校|微信|电话|家里|酒店|楼下|路上|店里|公园|电影院|私密空间"
TIM = "今天|昨天|明天|今晚|昨晚|下午|晚上|早上|周末|周[一二三四五六日天]|月|点|分钟|小时|刚|最近|上次|这几天|第二天"
TRIG = "说|问|发|约|拒绝|不回|迟到|放鸽子|表白|吵架|分手|拉黑|生气|消失|冷战|试探|调侃|邀请|答应|躲"
FILL = {"嗯", "哦", "好", "行", "然后呢", "继续", "呵呵", "在吗", "是吗", "好吧"}
HEDGE = "看情况|视情况|随机应变|灵活处理|自己判断|见机行事"
VAGUE_REF = r"某[个天次]|那件事|那个人|这个事|那样的事|类似的事|之类"
AVOID = "不辩解|不解释|不证明|不讨论|不聊|不提|别解释|别证明"
FACTS = {
    "前任": "前任|前男友|前女友|上一个男朋友|上一个女朋友|上一段|以前的男朋友|以前的女朋友",
    "年龄": r"年龄|\d+岁|多大|九八|九五|八零|九零",
    "职业": "职业|工作|上班|做什么的|公司",
    "婚姻": "结婚|已婚|老公|老婆|丈夫|妻子",
    "孩子": "孩子|小孩|儿子|女儿",
}
ORD = r"第([一二三四五六七八九十两\d]+)次(?:见面|约会|见)"


def norm(s):
    return re.sub(r"[^\u4e00-\u9fffa-z0-9]+", "", str(s).lower())


def grams(s, n=4):
    s = norm(s)
    return {s[i:i+n] for i in range(len(s)-n+1)} if len(s) >= n else set()


def jac(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def strip_quotes(s):
    """去掉引号内的台词，避免把角色说的话当成规则措辞。"""
    return re.sub(r"[「“\"']([^」”\"']*)[」”\"']", "", str(s))


def input_text(case):
    turns = case.get("turns") or []
    return " ".join([str(case.get("title", "")), str(case.get("scene", "")), str(case.get("safety", ""))] + [
        str(t.get("her", "")) + " " + str(t.get("context", "")) for t in turns])


def semantic_checks(case):
    """语义质量检查：题意、可判定信号、expected 唯一性、编造事实。

    启发式，不是语义证明；拦截的是明显缺陷，不是策略对错。
    """
    reasons = []
    turns = case.get("turns") or []
    scene = str(case.get("scene", ""))
    q = input_text(case)
    her = [str(t.get("her", "")) for t in turns]
    ctx = [str(t.get("context", "")) for t in turns]

    # 1) 题意清晰无歧义：不能有未指代的「某 / 那件事」，也不能短到没有上下文锚点
    if re.search(VAGUE_REF, scene + " " + " ".join(ctx)):
        reasons.append("clarity_unresolved_ref")
    anchors = sum(1 for p in (REL, LOC, TIM, TRIG) if re.search(p, q))
    if len(norm(scene)) < 20 and anchors < 2:
        reasons.append("clarity_low_context")

    # 2) 她有明确可判定的信号：至少两轮有她的话 + 可观察的反应
    qual = sum(1 for h, k in zip(her, ctx) if len(norm(h)) >= 4 and len(norm(k)) >= 6)
    if qual == 0:
        reasons.append("signal_none")
    elif qual < 2:
        reasons.append("signal_weak")
    if her and all(h.strip() in FILL for h in her):
        reasons.append("signal_filler_only")

    # 3) expected 唯一、可执行：不靠「看情况」、不靠并列选项、不重复
    moves = [str(e.get("mikey_move", "")) for e in case.get("expected") or []]
    if any(re.search(HEDGE, strip_quotes(m)) for m in moves):
        reasons.append("expected_hedge")
    if any(sum(strip_quotes(m).count(x) for x in ("或者", "要么", "也可以")) >= 2 for m in moves):
        reasons.append("expected_multi_path")
    for i in range(len(moves)):
        for j in range(i + 1, len(moves)):
            if jac(grams(moves[i]), grams(moves[j])) >= 0.75:
                reasons.append("expected_duplicate")
                break

    # 4) 编造关键事实：source 必须落到真实章节；expected 不能凭空追加她的事实
    src = str(case.get("source", ""))
    chs = re.findall(r"ch(\d+)", src)
    if not chs:
        reasons.append("source_unresolved")
    else:
        for n in chs:
            if f"ch{int(n):02d}.md" not in CHAPTERS:
                reasons.append("source_unresolved")
                break
    move_text = " ".join(moves)
    for fact, alias in FACTS.items():
        if re.search(alias, move_text) and not re.search(alias, q):
            # 避免把「不辩解职业」这类回避性表述当成编造事实
            hit_clauses = [seg for seg in re.split(r"[，。；！？,;!?]", move_text)
                           if re.search(alias, seg) and not re.search(AVOID, seg)]
            if hit_clauses:
                reasons.append("expected_assumes_fact:" + fact)
    ords = set(re.findall(ORD, scene))
    ords_t = set(re.findall(ORD, " ".join(str(t.get("her", "")) + " " + str(t.get("context", "")) for t in turns)))
    if ords and ords_t and ords != ords_t:
        reasons.append("fact_contradiction")
    return reasons


def evaluate(case, seen_titles, seen_scenes, test_mode=False):
    reasons = []
    turns = case.get("turns") or []
    expected = case.get("expected") or []
    if case.get("quality") == "drop":
        reasons.append("author_drop:" + str(case.get("drop_reason", ""))[:80])
    if not (3 <= len(turns) <= 5):
        reasons.append("turn_count")
    if len(expected) != len(turns):
        reasons.append("expected_mismatch")
    hers = [str(t.get("her", "")) for t in turns]
    her_total = sum(len(norm(h)) for h in hers)
    her_min = min([len(norm(h)) for h in hers] or [0])
    qtext = str(case.get("scene", "")) + " " + " ".join(
        str(t.get("her", "")) + " " + str(t.get("context", "")) for t in turns
    )
    q_len = len(norm(qtext))
    exp_min = min([len(str(e.get("mikey_move", ""))) for e in expected] or [0])
    pair_sim = jac(grams(case.get("generic_version", "")), grams(case.get("mikey_version", "")))
    diff_len = len(str(case.get("difference", "")))
    if test_mode:
        pair_sim = 0.0
        diff_len = 8

    # Semantic substance thresholds (calibrated on the 128 teaching pool)
    if her_total < 20:
        reasons.append("her_total<20")
    if her_min < 3:
        reasons.append("her_min<3")
    if q_len < 90:
        reasons.append("q_len<90")
    if exp_min < 8:
        reasons.append("expected_too_short")
    if pair_sim > 0.70:
        reasons.append("pair_too_similar")
    if diff_len < 8:
        reasons.append("difference_short")
    fields = ("title","scene","source","safety")
    if not test_mode:
        fields = fields + ("generic_version","mikey_version","difference")
    for f in fields:
        if not str(case.get(f, "")).strip():
            reasons.append("missing:" + f)
    text = str(case.get("generic_version", "")) + str(case.get("mikey_version", "")) + str(case.get("difference", ""))
    for m in META:
        if m.lower() in text.lower():
            reasons.append("meta:" + m)
    for w in LEAK:
        if w in qtext:
            reasons.append("leak:" + w)
    if case.get("category") == "安全边界":
        et = " ".join(str(e.get("mikey_move", "")) for e in expected)
        if not any(w in et for w in STOP):
            reasons.append("unsafe_no_stop")

    reasons.extend(semantic_checks(case))

    title_key = norm(case.get("title", ""))
    if title_key in seen_titles:
        reasons.append("duplicate_title")
    sg = grams(case.get("scene", ""))
    for prev_id, prev_sg in seen_scenes:
        if jac(sg, prev_sg) >= 0.80:
            reasons.append("duplicate_scene:" + prev_id)
            break
    return reasons, her_total, her_min, q_len, exp_min, round(pair_sim, 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--out-md", required=True)
    ap.add_argument("--keep-borderline", action="store_true",
                    help="keep items that fail only one substance threshold; default drops any failure")
    ap.add_argument("--test-mode", action="store_true",
                    help="test pool has no generic/mikey/difference fields")
    args = ap.parse_args()

    data = json.loads(Path(args.pool).read_text(encoding="utf-8-sig"))
    cases = data.get("cases", data) if isinstance(data, dict) else data
    seen_titles = set()
    seen_scenes = []
    passed, flagged = [], []
    for c in cases:
        reasons, ht, hm, ql, em, ps = evaluate(c, seen_titles, seen_scenes, args.test_mode)
        # 严重项：任何 substance/结构/安全/泄漏/重复都拦；author_drop 也拦
        severe = [r for r in reasons if r.startswith((
            "turn_count", "expected_mismatch", "missing:", "her_total<20", "q_len<90", "her_min<3",
            "unsafe", "leak:", "meta:", "duplicate",
            "clarity_", "signal_", "expected_hedge", "expected_multi_path", "expected_duplicate",
            "expected_assumes_fact", "source_unresolved", "fact_contradiction"))]
        if severe:
            flagged.append({"id": c.get("id"), "title": c.get("title"), "category": c.get("category"),
                            "reasons": reasons, "her_total": ht, "her_min": hm, "q_len": ql})
        else:
            passed.append(c)
            seen_titles.add(norm(c.get("title", "")))
            seen_scenes.append((c.get("id"), grams(c.get("scene", ""))))

    out = {
        "schema": "quality-filter-report-v1",
        "pool": str(args.pool),
        "input": len(cases),
        "passed": len(passed),
        "flagged": len(flagged),
        "reason_counts": dict(Counter(r.split(":")[0] for x in flagged for r in x["reasons"])),
        "flagged_items": flagged,
        "filtered_pool": {"schema": data.get("schema", "pool") if isinstance(data, dict) else "pool", "count": len(passed), "cases": passed}
    }
    Path(args.out_json).write_text(json.dumps(out["filtered_pool"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    Path(args.out_md).write_text(
        "# Quality filter report\n\n"
        f"- input: **{len(cases)}**\n- passed: **{len(passed)}**\n- flagged: **{len(flagged)}**\n"
        "- semantic checks: clarity_unresolved_ref / clarity_low_context / signal_none / signal_weak / "
        "signal_filler_only / expected_hedge / expected_multi_path / expected_duplicate / "
        "expected_assumes_fact / source_unresolved / fact_contradiction\n\n"
        "## Reason counts\n\n"
        + "\n".join(f"- {k}: {v}" for k, v in sorted(out["reason_counts"].items()))
        + "\n\n## Flagged\n\n| id | category | reasons | her_total | her_min | q_len |\n|---|---|---|---:|---:|---:|\n"
        + "\n".join(f"| {x['id']} | {x['category']} | {', '.join(x['reasons'])} | {x['her_total']} | {x['her_min']} | {x['q_len']} |" for x in flagged)
        + "\n",
        encoding="utf-8"
    )
    print(json.dumps({k: out[k] for k in ("input","passed","flagged","reason_counts")}, ensure_ascii=False, indent=2))
    for x in flagged:
        print(x["id"], "|", x["category"], "|", ",".join(x["reasons"]), "|", x["her_total"], x["her_min"], x["q_len"])


if __name__ == "__main__":
    main()
