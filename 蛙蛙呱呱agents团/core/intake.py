# -*- coding: utf-8 -*-
"""core.intake —— R01 接活：动态问组 + brief + 用户签字。

规则（SOP v5.1，2026-11-29）：
    1. 问组按意图类型动态生成（10–20 问），不是固定 12 问；
    2. 每题带 `changes_decisions`：答案不改变拆卡的问题不进问组；
    3. 意图里已经说清的口径（地域/时间/预算/数据/渠道…）不再重复问；
    4. 有效回答少于 `min_answers`（问组的 70%，至少 6）→ 不许拆卡；
    5. brief 未签字 → 拆卡线拒绝发卡。

意图类型：research（行业调研）/ data（数据分析）/ selection（选品决策）/
diagnosis（诊断复盘）。同一类型内，上下文问句会按意图里的已知信息自动裁剪。
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

MIN_ANSWERS = 10       # 旧项目/缺字段时的兜底门槛
MIN_ANSWER_FLOOR = 6   # 动态问组的最低有效回答

# 意图类型关键词（顺序即优先级）
TYPE_PATTERNS = [
    ("data", ("数据", "报表", "指标", "看板", "csv", "excel", "字段", "口径")),
    ("diagnosis", ("复盘", "诊断", "异常", "下滑", "下降", "跌", "归因", "问题出在")),
    ("selection", ("选品", "品牌", "品类", "爆品", "选哪个", "sku", "单品")),
    ("research", ("市场", "行业", "规模", "调研", "竞品", "进入", "格局", "机会")),
]

# 已知信息识别：命中就不再问对应问题
_RE_REGION = re.compile(r"(全国|[\u4e00-\u9fa5]{2,6}(?:省|市(?!场)|区(?!域)|县|盟|州))")
_RE_TIME = re.compile(r"(20\d{2}|近[一二三1-3]年|最近一年|同比|环比|季度|月度|今年|去年)")
_RE_COMPETITOR = re.compile(r"(竞品|对标|竞争对手|头部|对比)")
_RE_DATA = re.compile(r"(已有|手上有|现有|数据|报告|结论|报表)")
_RE_BUDGET = re.compile(r"(预算|\d+(?:万|亿|万元|亿元))")
_RE_CANDIDATE = re.compile(r"(候选|备选|必须包含|必选)")
_RE_CHANNEL = re.compile(r"(线上|线下|渠道|门店|电商|平台)")

# 4 个决策锚点：永远出现，且是拆卡/问题树的前置
DECISION_QUESTIONS = [
    {"group": "决策", "text": "这份东西支持哪个决定（选 A/B、做不做、何时做、定什么价）？谁拍板？",
     "changes_decisions": True, "why": "决定问题树与结论口径"},
    {"group": "决策", "text": "不做会怎样？什么情况算失败？",
     "changes_decisions": True, "why": "决定证据门槛与止损线"},
    {"group": "决策", "text": "成功标准是什么？三个月后什么算这活干成？",
     "changes_decisions": True, "why": "决定验收口径"},
    {"group": "决策", "text": "本次明确不回答什么？哪些结论不能出现（合规/政治/内部敏感）？",
     "changes_decisions": True, "why": "决定拆卡边界"},
]

# 按意图类型的上下文问组
CONTEXT_PACKS = {
    "research": [
        {"group": "上下文", "text": "看全国、目标省，还是市县级？",
         "changes_decisions": True, "why": "决定空间维度与来源", "skip_if": _RE_REGION},
        {"group": "上下文", "text": "看最近一年、近三年，还是某个基期？同比还是环比？",
         "changes_decisions": True, "why": "决定期次与趋势判断", "skip_if": _RE_TIME},
        {"group": "上下文", "text": "竞争对手或对标是谁？你更想赢哪一点？",
         "changes_decisions": True, "why": "决定对照主体", "skip_if": _RE_COMPETITOR},
        {"group": "上下文", "text": "手上已有哪些数据/结论/报告？",
         "changes_decisions": True, "why": "决定是否还要外部采集", "skip_if": _RE_DATA},
        {"group": "上下文", "text": "时间、预算、人手各是什么量级？",
         "changes_decisions": False, "why": "只影响研究深度，不改结论", "skip_if": _RE_BUDGET},
    ],
    "data": [
        {"group": "上下文", "text": "数据覆盖哪个时间段？能否做趋势？",
         "changes_decisions": True, "why": "决定期次与可比性", "skip_if": _RE_TIME},
        {"group": "上下文", "text": "金额是 GMV 还是零售额？含税否？单位量级是什么？",
         "changes_decisions": True, "why": "决定口径与可复算"},
        {"group": "上下文", "text": "每行代表什么（订单/门店/天）？",
         "changes_decisions": True, "why": "决定粒度与聚合方式"},
        {"group": "上下文", "text": "这份数据最想回答哪 3 个问题？",
         "changes_decisions": True, "why": "决定分析主线"},
        {"group": "上下文", "text": "用什么工具分析？有没有既有看板？",
         "changes_decisions": False, "why": "只影响交付形态"},
    ],
    "selection": [
        {"group": "上下文", "text": "候选品类/品牌从哪来？有没有必须包含的对象？",
         "changes_decisions": True, "why": "决定候选池", "skip_if": _RE_CANDIDATE},
        {"group": "上下文", "text": "现有线上线下渠道能覆盖哪些？主推哪个？",
         "changes_decisions": True, "why": "决定可达性", "skip_if": _RE_CHANNEL},
        {"group": "上下文", "text": "试销或采购预算多少？",
         "changes_decisions": True, "why": "决定试销规模", "skip_if": _RE_BUDGET},
        {"group": "上下文", "text": "最低可接受毛利和周转是多少？",
         "changes_decisions": True, "why": "决定一票否决线"},
        {"group": "上下文", "text": "试销失败能承受多大损失？",
         "changes_decisions": True, "why": "决定风险边界"},
    ],
    "diagnosis": [
        {"group": "上下文", "text": "哪个指标、从什么时候开始异常？幅度多大？",
         "changes_decisions": True, "why": "决定问题起点"},
        {"group": "上下文", "text": "已经排除了哪些原因？依据是什么？",
         "changes_decisions": True, "why": "避免重复排查"},
        {"group": "上下文", "text": "现在能动的是什么（价格/渠道/产品/人）？",
         "changes_decisions": True, "why": "决定可执行动作"},
        {"group": "上下文", "text": "复盘看哪个时间段？和哪个基期比？",
         "changes_decisions": True, "why": "决定对照基线", "skip_if": _RE_TIME},
        {"group": "上下文", "text": "手上已有哪些数据/结论？",
         "changes_decisions": True, "why": "决定证据缺口", "skip_if": _RE_DATA},
    ],
}

# 交付口径：所有意图通用
DELIVERY_QUESTIONS = [
    {"group": "交付", "text": "口径有偏好吗（平台/统计、含税/不含）？",
     "changes_decisions": False, "why": "只影响口径标注"},
    {"group": "交付", "text": "结论落到什么颗粒度（品类/品牌/单品/门店）？",
     "changes_decisions": True, "why": "决定拆卡粒度"},
    {"group": "交付", "text": "报告给谁看？他习惯什么格式（一页纸/长报告/PPT）？",
     "changes_decisions": False, "why": "只影响交付形态"},
]


def intent_type(intent: str) -> str:
    text = str(intent or "").lower()
    for name, keys in TYPE_PATTERNS:
        if any(k.lower() in text for k in keys):
            return name
    return "research"


def questions_for(intent: str) -> List[Dict[str, Any]]:
    """按意图动态生成问组：决策锚点 + 该类型上下文（裁掉已知项）+ 交付口径。"""
    text = str(intent or "")
    tpl = list(DECISION_QUESTIONS)
    for q in CONTEXT_PACKS.get(intent_type(text), CONTEXT_PACKS["research"]):
        rule = q.get("skip_if")
        if rule is not None and rule.search(text):
            continue
        tpl.append(q)
    tpl += DELIVERY_QUESTIONS
    out = []
    for i, q in enumerate(tpl, 1):
        out.append({
            "id": f"I{i}", "group": q["group"], "text": q["text"],
            "changes_decisions": bool(q.get("changes_decisions", True)),
            "why": q.get("why", ""),
        })
    return out


def min_answers_for(questions: List[Dict[str, Any]]) -> int:
    n = len(questions or [])
    return max(MIN_ANSWER_FLOOR, min(n, math.ceil(n * 0.7)))


# 兼容旧引用：默认按行业调研生成（不裁剪）
QUESTIONS: List[Dict[str, str]] = questions_for("")


def _w(p: Path, obj: Any) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def _r(p: Path, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:  # noqa: BLE001
        return default


def _questions_of(intake: Dict[str, Any]) -> List[Dict[str, Any]]:
    return list(intake.get("questions") or QUESTIONS)


def _min_of(intake: Dict[str, Any]) -> int:
    return int(intake.get("min_answers") or MIN_ANSWERS)


def start(project: Path, intent: str) -> Dict[str, Any]:
    project = Path(project)
    qs = questions_for(intent)
    intake = {
        "schema": "dsh.intake/v1",
        "intent": intent,
        "intent_type": intent_type(intent),
        "questions": qs,
        "answers": {},
        "status": "pending",
        "min_answers": min_answers_for(qs),
    }
    _w(project / "intake.json", intake)
    brief = {
        "schema": "dsh.brief/v1",
        "problem": "",
        "decision": "",
        "audience": "",
        "success": "",
        "scope": {"in": [], "out": []},
        "panel_plan": [],
        "challenges": [],
        "signed": None,
    }
    _w(project / "brief.json", brief)
    return {"ok": True, "intake": str(project / "intake.json"),
            "intent_type": intake["intent_type"], "questions": len(qs),
            "min_answers": intake["min_answers"]}


def show(project: Path) -> Dict[str, Any]:
    project = Path(project)
    intake = _r(project / "intake.json") or {}
    qs = _questions_of(intake)
    return {"intent_type": intake.get("intent_type") or intent_type(
                str(intake.get("intent") or "")),
            "questions": qs, "answers": intake.get("answers") or {},
            "status": intake.get("status"), "min_answers": _min_of(intake)}


def answer(project: Path, pairs: List[str], by: str = "user") -> Dict[str, Any]:
    """pairs: I1=... I2=...

    `by` 记录答案是谁给的（2026-11-22）：只有 user 才算用户确认；
    agent 代填会留在 answered_by 里，preflight/签 brief 都不认。
    """
    project = Path(project)
    intake = _r(project / "intake.json") or {}
    questions = _questions_of(intake)
    valid = {q["id"] for q in questions}
    answers = intake.get("answers") or {}
    by_map = intake.get("answered_by") or {}
    by = "user" if str(by).lower() == "user" else "agent"
    for p in pairs:
        if "=" not in p:
            continue
        k, v = p.split("=", 1)
        k = k.strip().upper()
        if k in valid and v.strip():
            answers[k] = v.strip()
            by_map[k] = by
    intake["answers"] = answers
    intake["answered_by"] = by_map
    user_n = sum(1 for k in answers if by_map.get(k) == "user")
    intake["user_answers"] = user_n
    ok_count = len(answers)
    min_n = _min_of(intake)
    intake["status"] = ("complete" if ok_count >= min_n and user_n >= min_n
                        else "pending")
    _w(project / "intake.json", intake)
    return {"ok": ok_count >= min_n, "answered": ok_count,
            "user_answered": user_n, "min": min_n, "total": len(questions),
            "status": intake["status"],
            "note": (f"用户确认的回答 {user_n}/{min_n} 条；"
                     "agent 代填不算，签 brief 会被拒"
                     if user_n < min_n else "答案由用户确认")}


def complete(project: Path) -> bool:
    intake = _r(Path(project) / "intake.json") or {}
    return len(intake.get("answers") or {}) >= _min_of(intake)


def sign_brief(project: Path, by: str = "user", user_said: str = "") -> Dict[str, Any]:
    """签 brief（2026-11-22 起）：必须是用户本人确认，并留一句用户原话。

    agent 代答、没有原话、用户答案不足 min_answers，三者任一 → 拒签。
    """
    import hashlib
    import time
    project = Path(project)
    brief = _r(project / "brief.json") or {}
    intake = _r(project / "intake.json") or {}
    min_n = _min_of(intake)
    if not complete(project):
        return {"ok": False,
                "error": f"intake 有效回答不足 {min_n} 个，不能签 brief"}
    user_n = int(intake.get("user_answers") or 0)
    if user_n < min_n:
        return {"ok": False,
                "error": f"用户确认的回答只有 {user_n} 条（需 ≥{min_n}）；"
                         "agent 代填不算，请把问题问给用户后重填"}
    if str(by).lower() != "user":
        return {"ok": False, "error": "brief 只能由 user 签；agent 不能代签"}
    if len(str(user_said or "").strip()) < 6:
        return {"ok": False,
                "error": "缺用户原话：--user-said \"用户对目标的一句确认\""}
    brief["problem"] = brief.get("problem") or str(intake.get("intent") or "")
    brief["answers"] = intake.get("answers") or {}
    raw = json.dumps(brief, ensure_ascii=False, sort_keys=True).encode("utf-8")
    brief["signed"] = {"by": "user", "user_said": str(user_said).strip(),
                       "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                       "sha": hashlib.sha256(raw).hexdigest()[:16]}
    _w(project / "brief.json", brief)
    return {"ok": True, "signed": brief["signed"]}


def signed(project: Path) -> Optional[Dict[str, Any]]:
    brief = _r(Path(project) / "brief.json") or {}
    return brief.get("signed")
