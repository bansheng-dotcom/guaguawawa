# -*- coding: utf-8 -*-
"""s08 独立盲审（blind_audit）：不看作者自述，只从正文本身找 10 类硬矛盾。

定位：现有确定性规则做的是"按清单自查"，抓不住数字张冠李戴、口径混用、
因果越界。本技能加一层机械盲审——只读正文，不读作者的解释性声明，
用正则与局部窗口找正文内部的自相矛盾；同时产出 judge_request，
供外部模型做二次评审（本技能自身不调用任何外部模型）。

10 类硬矛盾（code）：
  SIGN_FLIP          结论方向词与所引数字符号相反
  CALIBER_MIX        同一指标出现不同单位/不同统计范围（含税与不含税、万元与亿元）
  CONCL_NUM_MISMATCH 结论里的数字在正文表格/段落中找不到相同值
  MISSING_SOURCE     数字附近 80 字内无来源标记
  UNIT_ERROR         % 与百分点同值混用、元与万元/亿元同值混用
  TIME_MISMATCH      对比两数但期间标注不一致（同比却跨季度）
  BASE_MISMATCH      构成项占比之和不在 95–105%
  N_SUM_ERROR        声明样本量 n 与分组数之和不一致
  CAUSAL_OVERREACH   出现导致/因为/归因于，但附近无对照或机制证据词
  MISSING_BOUNDARY   结论段落没有边界/不适用/仅在/前提/假设等限定词

纯标准库，中文输出，代码注释中文。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from . import _common as c

NAME = "blind_audit"
DESC = "独立盲审：只读正文、不看作者自述，机械检出 10 类硬矛盾（数字/口径/因果/边界）"

EXAMPLES = [
    "blind_audit run --input draft.md",
    "blind_audit run --input draft.md --out artifacts/blind_audit.json",
]

RETURNS = {
    "run": {
        "findings": "逐条 {code, severity(block|warn), evidence, message}",
        "by_code": "按错误码计数（只列命中项）",
        "verdict": "PASS / WARN / BLOCK",
        "finding_count": "命中总数",
        "block_count": "阻断级命中数",
        "warn_count": "提示级命中数",
        "judge_request": "外置模型二次评审请求包 {model_agnostic, rubric, draft_digest}",
    },
}

NOT_FOR = [
    "不做内容改写：只记录矛盾，不替作者重写正文或补数据",
    "不做合规法律判断：口径/来源问题只做机械核对，不判定法律风险",
    "不替代人工终审：盲审是筛子，最终签发仍需评审官或人工确认",
]

ACTIONS = {
    "run": "对一份正文（md 或 json）做 10 类硬矛盾盲审，可另存结果 JSON",
}

# 10 类错误码与默认严重度（block 需返工，warn 需复核）
CODE_SPEC: List[Tuple[str, str, str]] = [
    ("SIGN_FLIP", "block", "结论方向词（上升/增长/提升/改善/好转）与所引数字符号相反"),
    ("CALIBER_MIX", "block", "同一指标出现不同单位或不同统计范围（% 与百分点、含税/不含税、万/亿）"),
    ("CONCL_NUM_MISMATCH", "block", "结论中的数字在正文表格/段落中找不到相同值"),
    ("MISSING_SOURCE", "warn", "数字附近 80 字内无来源标记（来源：/[来源]/脚注/http）"),
    ("UNIT_ERROR", "warn", "% 与 pp 混用、元/万元/亿元混用"),
    ("TIME_MISMATCH", "block", "对比两数但期间标注不一致（如 Q2 vs Q3 却说同比、2025 vs 2026 混用）"),
    ("BASE_MISMATCH", "block", "构成项占比之和不在 95–105%"),
    ("N_SUM_ERROR", "block", "声明样本量 n 与分组数之和不一致"),
    ("CAUSAL_OVERREACH", "warn", "出现导致/因为/归因于，但附近无对照/机制证据词"),
    ("MISSING_BOUNDARY", "warn", "结论段落无边界/不适用/仅在/前提/假设等限定词"),
]

# 交给外部模型二次评审的评分表（与代码无关，模型无关）
RUBRIC: List[Dict[str, str]] = [
    {"code": code, "severity": sev, "question": f"正文是否存在「{desc}」？"}
    for code, sev, desc in CODE_SPEC
]

# --------------------------------------------------------------------------- #
# 文本预处理与数字切词
# --------------------------------------------------------------------------- #
_FULLWIDTH = {
    "０": "0", "１": "1", "２": "2", "３": "3", "４": "4",
    "５": "5", "６": "6", "７": "7", "８": "8", "９": "9",
    "％": "%", "．": ".", "－": "-", "＋": "+",
}

_NUM_PAT = r"-?\d[\d,]*(?:\.\d+)?"
_UNIT_PAT = r"(个百分点|pp|亿元|万元|%|元)"
_TOKEN_RE = re.compile(
    rf"(?<![A-Za-z0-9_.])(?P<num>{_NUM_PAT})\s*(?P<unit>{_UNIT_PAT})")

_UNIT_CAT = {
    "%": "pct", "个百分点": "pp", "pp": "pp",
    "万元": "wan", "亿元": "yi", "元": "yuan",
}

# 指标词（长的在前，保证「毛利率」不被「毛利」抢先）
_METRICS = ["毛利率", "毛利额", "客单价", "转化率", "复购率", "订单量",
            "销售额", "成交额", "收入", "营收", "毛利", "利润", "GMV"]

_SENT_SPLIT = re.compile(r"(?<=[。！？；;])|\n+")


def _normalize(text: str) -> str:
    return str(text).translate(str.maketrans(_FULLWIDTH))


def _tokens(text: str) -> List[Dict[str, Any]]:
    """抽取带单位的数字：{value, raw, unit, cat, start, end}。"""
    toks: List[Dict[str, Any]] = []
    for m in _TOKEN_RE.finditer(text):
        raw_num = m.group("num")
        try:
            val = float(raw_num.replace(",", ""))
        except ValueError:
            continue
        unit = m.group("unit")
        toks.append({
            "value": val, "raw": raw_num, "unit": unit,
            "cat": _UNIT_CAT.get(unit, ""),
            "start": m.start(), "end": m.end(),
        })
    return toks


def _sentences(text: str) -> List[str]:
    return [s for s in _SENT_SPLIT.split(text) if s and s.strip()]


def _snippet(text: str, start: int, end: Optional[int] = None,
             radius: int = 30) -> str:
    a = max(0, start - radius)
    b = min(len(text), (start if end is None else end) + radius)
    s = re.sub(r"\s+", " ", text[a:b]).strip()
    return s[:100]


def _finding(code: str, severity: str, evidence: str, message: str) -> Dict[str, Any]:
    return {"code": code, "severity": severity,
            "evidence": evidence, "message": message}


# --------------------------------------------------------------------------- #
# 结论段切分：优先按「结论/小结/总结/综上」标题，其次取最后一段
# --------------------------------------------------------------------------- #
_CONCL_HEAD = re.compile(r"^(#+\s*)?(结论|小结|总结|综上|综合来看|因此)")


def _split_conclusion(text: str) -> Tuple[str, str]:
    lines = text.splitlines()
    for i, line in enumerate(lines):
        s = line.strip()
        if i > 0 and _CONCL_HEAD.match(s):
            return "\n".join(lines[:i]), "\n".join(lines[i:])
    paras = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    if len(paras) >= 2:
        return "\n\n".join(paras[:-1]), paras[-1]
    return text, text


# --------------------------------------------------------------------------- #
# 1. SIGN_FLIP：方向词后紧跟负数
# --------------------------------------------------------------------------- #
_DIRECTION_RE = re.compile(r"(上升|增长|提升|改善|好转|提高|增加)")


def _detect_sign_flip(text: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for m in _DIRECTION_RE.finditer(text):
        window = text[m.start():min(len(text), m.start() + 25)]
        for t in _tokens(window):
            if t["value"] < 0:
                end_abs = m.start() + t["end"]
                out.append(_finding(
                    "SIGN_FLIP", "block", _snippet(text, m.start(), end_abs),
                    f"方向词「{m.group(1)}」后出现负数 {t['raw']}{t['unit']}，方向与数字符号相反"))
                break
    return out


# --------------------------------------------------------------------------- #
# 2. CALIBER_MIX：同指标含税/不含税并列，或万元/亿元同值并列
# --------------------------------------------------------------------------- #
def _metric_tokens(text: str, metric: str, gap: int = 15) -> List[Dict[str, Any]]:
    """取紧跟在某指标词后面（15 字内）的数字。"""
    toks = _tokens(text)
    picked: List[Dict[str, Any]] = []
    for m in re.finditer(re.escape(metric), text):
        for t in toks:
            if 0 <= t["start"] - m.end() <= gap:
                picked.append(t)
    return picked


def _detect_caliber_mix(text: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for metric in _METRICS:
        inc, exc = [], []
        for m in re.finditer(re.escape(metric), text):
            win = text[max(0, m.start() - 12):m.end() + 16]
            if "不含税" in win:
                exc.append(m.start())
            elif "含税" in win:
                inc.append(m.start())
        if inc and exc:
            out.append(_finding(
                "CALIBER_MIX", "block", _snippet(text, inc[0]),
                f"同一指标「{metric}」同时出现含税与不含税口径"))
            break
    # 万元 / 亿元同值并列（换算后本应差 1 万倍）
    for metric in _METRICS:
        toks = _metric_tokens(text, metric)
        wan = [t for t in toks if t["cat"] == "wan"]
        yi = [t for t in toks if t["cat"] == "yi"]
        if wan and yi:
            for a in wan:
                for b in yi:
                    if abs(a["value"] - b["value"]) <= max(0.01, abs(a["value"]) * 0.001):
                        out.append(_finding(
                            "CALIBER_MIX", "block", _snippet(text, a["start"]),
                            f"同一指标「{metric}」以 {a['raw']} 万元 与 {b['raw']} 亿元 并列，量级矛盾"))
                        return out
    return out


# --------------------------------------------------------------------------- #
# 3. CONCL_NUM_MISMATCH：结论数字在正文中找不到
# --------------------------------------------------------------------------- #
def _detect_concl_num(text: str) -> List[Dict[str, Any]]:
    body, concl = _split_conclusion(text)
    if concl == body:
        return []
    body_keys = {(t["cat"], round(t["value"], 3)) for t in _tokens(body)}
    out: List[Dict[str, Any]] = []
    seen = set()
    for t in _tokens(concl):
        key = (t["cat"], round(t["value"], 3))
        if key in body_keys or key in seen:
            continue
        seen.add(key)
        out.append(_finding(
            "CONCL_NUM_MISMATCH", "block", _snippet(concl, t["start"], t["end"]),
            f"结论数字 {t['raw']}{t['unit']} 在正文/表格中找不到相同值"))
    return out


# --------------------------------------------------------------------------- #
# 4. MISSING_SOURCE：数字 ±80 字内无来源标记
# --------------------------------------------------------------------------- #
_SRC_MARKERS = ("来源", "数据源", "出处", "http", "https", "[来源]", "注：", "脚注")


def _detect_missing_source(text: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    seen = set()
    for t in _tokens(text):
        win = text[max(0, t["start"] - 80):t["end"] + 80]
        if any(mk in win for mk in _SRC_MARKERS):
            continue
        key = round(t["value"], 3)
        if key in seen:
            continue
        seen.add(key)
        out.append(_finding(
            "MISSING_SOURCE", "warn", _snippet(text, t["start"], t["end"]),
            f"数字 {t['raw']}{t['unit']} 附近 80 字内没有来源标记"))
    return out


# --------------------------------------------------------------------------- #
# 5. UNIT_ERROR：% 与百分点同值混用；元与万元/亿元同值混用
# --------------------------------------------------------------------------- #
def _detect_unit_error(text: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    seen = set()
    for sent in _sentences(text):
        toks = _tokens(sent)
        pcts = [t for t in toks if t["cat"] == "pct"]
        pps = [t for t in toks if t["cat"] == "pp"]
        for a in pcts:
            for b in pps:
                if abs(a["value"] - b["value"]) <= max(0.05, abs(a["value"]) * 0.01):
                    key = round(a["value"], 2)
                    if key in seen:
                        continue
                    seen.add(key)
                    out.append(_finding(
                        "UNIT_ERROR", "warn", _snippet(sent, a["start"], b["end"]),
                        f"百分比与百分点同值混用：{a['raw']}% 与 {b['raw']} 个百分点"))
    for metric in _METRICS:
        toks = _metric_tokens(text, metric)
        yuan = [t for t in toks if t["cat"] == "yuan"]
        big = [t for t in toks if t["cat"] in ("wan", "yi")]
        for a in yuan:
            for b in big:
                if abs(a["value"] - b["value"]) <= max(0.01, abs(a["value"]) * 0.001):
                    out.append(_finding(
                        "UNIT_ERROR", "warn", _snippet(text, a["start"], b["end"]),
                        f"同一指标「{metric}」同值 {a['raw']} 元 与 {b['raw']} {b['unit']} 量级矛盾"))
                    return out
    return out


# --------------------------------------------------------------------------- #
# 6. TIME_MISMATCH：同比却跨季度；环比却跨年份
# --------------------------------------------------------------------------- #
def _quarters(sent: str) -> set:
    qs = set()
    for q in re.findall(r"Q([1-4])", sent):
        qs.add(q)
    for cn in re.findall(r"([一二三四])季度", sent):
        qs.add(str("一二三四".index(cn) + 1))
    return qs


def _detect_time_mismatch(text: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for sent in _sentences(text):
        if "同比" in sent and len(_quarters(sent)) >= 2:
            qs = sorted(_quarters(sent))
            out.append(_finding(
                "TIME_MISMATCH", "block", _snippet(sent, 0, len(sent)),
                f"标注「同比」却跨季度比较（涉及 Q{qs[0]} 与 Q{qs[-1]}）"))
        if "环比" in sent:
            years = set(re.findall(r"(20\d{2})", sent))
            if len(years) >= 2:
                out.append(_finding(
                    "TIME_MISMATCH", "block", _snippet(sent, 0, len(sent)),
                    f"标注「环比」却跨年份比较（{sorted(years)}）"))
    return out


# --------------------------------------------------------------------------- #
# 7. BASE_MISMATCH：构成项占比之和不在 95–105%
# --------------------------------------------------------------------------- #
_BASE_WORDS = ("构成", "占比", "结构", "份额")


def _detect_base_mismatch(text: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for line in text.splitlines():
        if not any(k in line for k in _BASE_WORDS):
            continue
        pcts = [t for t in _tokens(line) if t["cat"] == "pct"]
        if len(pcts) < 3:
            continue
        total = round(sum(t["value"] for t in pcts), 2)
        if not (95 <= total <= 105):
            out.append(_finding(
                "BASE_MISMATCH", "block", line.strip()[:100],
                f"构成项占比之和为 {total}%，不在 95–105% 区间"))
    return out


# --------------------------------------------------------------------------- #
# 8. N_SUM_ERROR：声明样本量 n 与分组数之和不一致
# --------------------------------------------------------------------------- #
_N_DECL_RE = re.compile(
    r"(?<![A-Za-z])(?:样本量|样本数|样本|n|N)\s*[=：:]\s*(\d[\d,]*)")
_GROUP_RE = re.compile(
    r"([A-Za-z\u4e00-\u9fa5]{1,6})\s*组\s*[=：:]?\s*(\d[\d,]*)")


def _detect_n_sum(text: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for m in _N_DECL_RE.finditer(text):
        try:
            n = int(m.group(1).replace(",", ""))
        except ValueError:
            continue
        window = text[m.end():m.end() + 160]
        groups = _GROUP_RE.findall(window)
        if len(groups) < 2:
            continue
        total = sum(int(g[1].replace(",", "")) for g in groups)
        if total != n:
            out.append(_finding(
                "N_SUM_ERROR", "block", _snippet(text, m.start(), m.end() + 80),
                f"声明样本量 n={n}，但分组数之和为 {total}（{'+'.join(g[1] for g in groups)}）"))
    return out


# --------------------------------------------------------------------------- #
# 9. CAUSAL_OVERREACH：因果词附近无对照/机制证据词
# --------------------------------------------------------------------------- #
_CAUSAL_RE = re.compile(r"(导致|因为|归因于|致使|造成)")
_MECH_WORDS = ("对照", "实验", "回归", "机制", "排除", "因果", "随机", "检验", "显著", "控制变量")


def _detect_causal(text: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for m in _CAUSAL_RE.finditer(text):
        win = text[max(0, m.start() - 60):m.end() + 60]
        if any(k in win for k in _MECH_WORDS):
            continue
        out.append(_finding(
            "CAUSAL_OVERREACH", "warn", _snippet(text, m.start()),
            f"出现因果词「{m.group(1)}」，但附近没有对照/实验/回归/机制等证据词"))
    return out


# --------------------------------------------------------------------------- #
# 10. MISSING_BOUNDARY：结论段无限定词
# --------------------------------------------------------------------------- #
_BOUNDARY_WORDS = ("边界", "不适用", "仅在", "前提", "假设", "局限",
                   "适用范围", "谨慎", "条件")


def _detect_missing_boundary(text: str) -> List[Dict[str, Any]]:
    _, concl = _split_conclusion(text)
    if any(k in concl for k in _BOUNDARY_WORDS):
        return []
    return [_finding(
        "MISSING_BOUNDARY", "warn", concl.strip().splitlines()[-1][:100] if concl.strip() else "",
        "结论段落没有边界/不适用/仅在/前提/假设等限定词")]


# --------------------------------------------------------------------------- #
# 汇总
# --------------------------------------------------------------------------- #
_DETECTORS = [
    _detect_sign_flip,
    _detect_caliber_mix,
    _detect_concl_num,
    _detect_missing_source,
    _detect_unit_error,
    _detect_time_mismatch,
    _detect_base_mismatch,
    _detect_n_sum,
    _detect_causal,
    _detect_missing_boundary,
]


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def audit_text(text: str) -> Dict[str, Any]:
    """对一段正文做盲审，返回 findings / by_code / verdict / judge_request。"""
    norm = _normalize(text)
    findings: List[Dict[str, Any]] = []
    for fn in _DETECTORS:
        findings.extend(fn(norm))
    by_code: Dict[str, int] = {}
    for f in findings:
        by_code[f["code"]] = by_code.get(f["code"], 0) + 1
    block_count = sum(1 for f in findings if f["severity"] == "block")
    warn_count = len(findings) - block_count
    verdict = "BLOCK" if block_count else ("WARN" if warn_count else "PASS")
    return {
        "findings": findings,
        "by_code": by_code,
        "verdict": verdict,
        "finding_count": len(findings),
        "block_count": block_count,
        "warn_count": warn_count,
        "judge_request": {
            "model_agnostic": True,
            "rubric": RUBRIC,
            "draft_digest": _digest(text),
        },
    }


# --------------------------------------------------------------------------- #
# 输入：md 直接读；json 取正文优先字段，否则递归拼接字符串
# --------------------------------------------------------------------------- #
_PRIORITY_KEYS = ("draft", "text", "markdown", "content", "body",
                  "report_text", "report", "conclusion", "summary")


def extract_text(obj: Any) -> str:
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        for k in _PRIORITY_KEYS:
            v = obj.get(k)
            if isinstance(v, str) and v.strip():
                return v
        parts = [extract_text(v) for v in obj.values()]
        return "\n".join(p for p in parts if p)
    if isinstance(obj, list):
        return "\n".join(extract_text(x) for x in obj)
    return ""


def load_input_text(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".json":
        data = c.load_json(path)
        text = extract_text(data)
        return text if text.strip() else json.dumps(data, ensure_ascii=False)
    return c.load_text(path)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def add_parser(sp) -> None:
    p = sp.add_parser(NAME, help=DESC)
    act = p.add_subparsers(dest="action", required=True)
    rp = act.add_parser("run", help=ACTIONS["run"])
    rp.add_argument("--input", required=True, help="正文文件（.md/.txt 或含正文的 .json）")
    rp.add_argument("--out", default=None, help="结果 JSON 另存路径（可选）")


def run(args) -> Dict[str, Any]:
    text = load_input_text(args.input)
    audited = audit_text(text)

    checks: List[Dict[str, Any]] = []
    for f in audited["findings"]:
        sev = "CRITICAL" if f["severity"] == "block" else "WARN"
        checks.append(c.ck(False, f["message"], f"blind:{f['code']}", sev,
                           code=f["code"], evidence=f["evidence"]))
    passed = audited["verdict"] == "PASS"
    checks.append(c.ck(passed,
                       "盲审通过：未发现 10 类硬矛盾" if passed
                       else f"盲审命中 {audited['finding_count']} 条（block {audited['block_count']}）",
                       "blind:audit",
                       "OK" if passed else ("CRITICAL" if audited["block_count"] else "WARN")))

    out = c.result(checks,
                   findings=audited["findings"],
                   by_code=audited["by_code"],
                   verdict=audited["verdict"],
                   finding_count=audited["finding_count"],
                   block_count=audited["block_count"],
                   warn_count=audited["warn_count"],
                   judge_request=audited["judge_request"],
                   next="按 findings 逐条复核；需模型复核时投递 judge_request"
                        if not passed else "无需返工")
    if getattr(args, "out", None):
        c.write_json(args.out, out)
    return out
