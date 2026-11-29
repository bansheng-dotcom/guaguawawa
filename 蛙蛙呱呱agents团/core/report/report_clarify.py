# -*- coding: utf-8 -*-
"""core.report.report_clarify —— 接任务先对齐意图，再拆卡（2026-11-20 起）。

问题出在哪（2026-11-20 个护测试复盘）：
- `brief` 的卡里写着「你要判断什么（自己定，不要等我给）」，
  `brief.json` 的 what_to_research 直接写「系统不预设问题清单」；
- 于是 6 张卡内容重叠、没人负责用户真正问的那几问；
- 用户也没机会在开工前说「我要的是品牌清单和爆品，不是宏观大盘」。

本模块只做第一段：把一句话变成一张**可审的澄清卡**——
我理解成什么、我准备答哪几问、我默认假设了什么、哪 3–5 件事需要你拍。
不拆卡、不发卡；拆卡在 `core.cards.pipeline`。

产物：`<项目>/clarify.json` + `<项目>/clarify.md`
确认：人改 json（或直接接受默认）后 `report clarify --dir <项目> --confirm`
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "dsh.report.clarify/v1"

# 问题类型 → 默认主责角色（只作初值，plan 阶段还会按关键词与能力重排）
TYPE_HINT = {
    "清单型": ["r05", "r06"],
    "量化型": ["r06", "r05"],
    "排序型": ["r05", "r06"],
    "价格型": ["r14", "r05"],
    "机制型": ["r15", "r05"],
    "时间型": ["r07", "r12"],
    "增长型": ["r12", "r07"],
    "归因型": ["r06", "r05"],
    "判断型": ["r05"],
}

# 关键词 → 角色（用于 plan 阶段加权；不改角色定义）
KEYWORD_ROLES = {
    "品类": ["r05"], "品牌": ["r05"], "竞品": ["r05"], "市场": ["r05"],
    "行业": ["r05"], "格局": ["r05"], "份额": ["r05"],
    "价格": ["r14"], "定价": ["r14"], "渠道": ["r14"], "电商": ["r14"],
    "平台": ["r14"], "客单": ["r14"],
    "调拨": ["r15"], "供应链": ["r15"], "库存": ["r15"], "物流": ["r15"],
    "产地": ["r15"], "工厂": ["r15"], "仓": ["r15"], "周转": ["r15"],
    "营销": ["r12"], "投放": ["r12"], "增长": ["r12"], "复购": ["r12"],
    "内容": ["r12"], "私域": ["r12"],
    "周期": ["r07"], "新品": ["r07"], "产品": ["r07"], "试销": ["r07"],
    "上市": ["r07"], "迭代": ["r07"],
    "销售": ["r06"], "数据": ["r06"], "增速": ["r06"], "规模": ["r06"],
    "测算": ["r06"], "对比": ["r06"],
    "成本": ["r03"], "毛利": ["r03"], "预算": ["r03"], "财务": ["r03"],
    "组织": ["r16"], "招聘": ["r16"], "人效": ["r16"],
}

# 问句里出现这些，判定问题类型（顺序即优先级）
TYPE_PATTERNS = [
    ("排序型", ("卖得好", "畅销", "最好", "排名", "前几", "头部", "爆")),
    ("价格型", ("价格", "定价", "多少钱", "价位", "价格带")),
    ("机制型", ("调拨", "怎么走", "机制", "流程", "怎么运作", "链路")),
    ("时间型", ("周期", "多久", "几个月", "多久能", "节奏")),
    ("增长型", ("如何", "怎么帮", "怎么提高", "提升", "打法", "营销")),
    ("量化型", ("多少", "规模", "占比", "增速", "增长率", "亿", "%")),
    ("清单型", ("有哪些", "哪些", "清单", "包括", "都有什么")),
    ("归因型", ("为什么", "原因", "导致", "驱动")),
]

# 拆句：中文标点；问号保留语义，但不去重问号
_SPLIT = re.compile(r"[；;。！!？?\n]+|(?<=[，,])\s*以及|以及|还有就是")
_SEG_SEP = re.compile(r"[，,]")

# 指令性前缀不是问题：`Use Skill: wawaguagua-agents 调用专家团 …` 这类不该进问句表
_NOISE = re.compile(
    r"(use\s*skill\s*[:：]\s*[\w\-.]+|调用专家团|调用专家|给我产出报告|"
    r"给我出个报告|产出报告)", re.I)
# 连接词开头的短片段（"请根据报告结论"）不是独立问题
_CONNECTIVE = re.compile(r"^(请|那么|以及|另外|但|而且|同时|然后|根据|依据|按照)")

# 句首口语前缀：只影响问句可读性，不动业务词
_LEAD_NOISE = re.compile(
    r"^(请问|帮我看看|帮我|帮忙看看|帮忙|请你|麻烦你|麻烦|我想要|我想了解|"
    r"我想知道|我想问一下|我想问|我想|我要|想要|能不能|能否|可不可以|可以|"
    r"看一下|看看|看下|了解一下|了解|分析一下|分析|关于|针对|请)")

# 问句特征词：保留短问（"规模多少"）并补齐问号
_Q_HINT = re.compile(r"(哪些|什么|怎么|怎样|为什么|如何|多少|多大|多久|多少钱|吗|呢|是否|几)")
# 句内口水连接词（"个护这个方向下面有哪些" → "个护有哪些"）
_FILLER = re.compile(r"(这个方向下面|这个方向|这方面|那方面)")

MAX_USER_ASKS = 10     # 原话最多拆成 10 问
MAX_BRANCHES = 5       # 问题树最多 5 支（MECE）

# 决策锚点缺失时，只问这 4 个；与 intake 的 I1–I4 是同一组问题，不重复提问
DECISION_QUESTIONS = [
    {"id": "D1", "ask": "这份东西支持哪个决定？谁拍板？", "intake_ref": "I1"},
    {"id": "D2", "ask": "不做会怎样？什么情况算失败？", "intake_ref": "I2"},
    {"id": "D3", "ask": "成功标准是什么？三个月后什么算这活干成？", "intake_ref": "I3"},
    {"id": "D4", "ask": "本次不回答什么？哪些结论不能出现？", "intake_ref": "I4"},
]

# 决策类型关键词：先判「要做什么决定」，再选对应的问题树
DECISION_KINDS = [
    ("entry", ("进入", "开拓", "布局", "新市场", "要不要做", "该不该做",
               "值不值得做", "要不要进", "想进", "进不进")),
    ("investment", ("投资", "投不投", "收购", "并购", "估值", "值得投")),
    ("pricing", ("定价", "价格带", "涨价", "降价", "售价", "多少钱", "价格")),
    ("supply", ("调拨", "供应链", "库存", "物流", "产地", "周转", "配送")),
    ("growth", ("增长", "投放", "营销", "获客", "复购", "转化", "私域", "拉新", "渠道")),
    ("selection", ("选品", "选哪个", "哪些品类", "哪些品牌", "爆品", "品类", "品牌",
                   "组合", "哪个值得")),
    ("org", ("组织", "招聘", "人效", "编制", "裁员", "团队结构")),
]

# 决策类型 → 3–5 支 MECE 问题树。
# 每支：(名称, 问题, 需要的数据, 方法, 证伪条件, 是否 critical branch)
BRANCH_PLANS = {
    "entry": [
        ("机会", "目标市场的规模、增速与真实需求，是否足以支撑进入？",
         "统计公报 / 行业报告 / 平台交易数据", "规模测算 + 需求分层",
         "若目标需求规模低于进入门槛，本支作废", False),
        ("竞争", "目标市场现有玩家、份额与进入壁垒是什么，我们凭什么赢？",
         "份额数据 / 竞品公开资料 / 渠道走访", "集中度 + 壁垒拆解",
         "若头部已锁定渠道且无差异化，本支作废", True),
        ("能力", "我方现有产品、渠道与供应链能否支撑进入？",
         "内部经营数据 / 产能 / 渠道覆盖", "能力差距分析",
         "若关键能力缺口无法在预算内补齐，本支作废", False),
        ("经济性", "进入目标的成本、回收期与退出条件是什么？",
         "成本测算 / 同类项目案例", "单位经济模型 + 情景分析",
         "若回收期超过决策期限，本支作废", False),
    ],
    "selection": [
        ("需求", "候选品类 / 品牌的需求规模与增速如何？",
         "品类销售数据 / 搜索与内容热度", "规模与增速测算",
         "若需求集中在少数一次性场景，本支作废", False),
        ("竞争", "候选对象的份额、集中度与价格带怎么分布？",
         "份额数据 / 平台榜单 / 价格监测", "集中度 + 价格带分析",
         "若头部份额稳定且无价格空档，本支作废", True),
        ("匹配", "与我方渠道、客群与供应链的匹配度如何？",
         "内部渠道与客群数据 / 供应链能力", "匹配度矩阵",
         "若关键渠道或供应链不匹配，本支作废", False),
        ("经济性", "毛利、周转与试销风险是什么，什么情况下不成立？",
         "成本与毛利数据 / 试销样本", "单位经济模型 + 敏感性",
         "若毛利无法覆盖获客与履约成本，本支作废", False),
    ],
    "pricing": [
        ("支付意愿", "目标客群的价格敏感度与支付意愿如何？",
         "成交价分布 / 调研或访谈", "价格弹性 + 价格带测试",
         "若支付意愿与成本线无交集，本支作废", False),
        ("竞品价格", "竞品价格带与促销节奏是什么？",
         "竞品价格监测 / 促销记录", "价格带与促销强度分析",
         "若竞品价格持续下探且无差异，本支作废", True),
        ("成本", "成本结构与最低可接受毛利是多少？",
         "成本明细 / 履约费用", "成本拆解 + 盈亏平衡",
         "若成本线高于市场可接受价，本支作废", False),
        ("渠道", "各渠道的加价率与接受度如何？",
         "渠道报价 / 经销商政策", "渠道加价链分析",
         "若渠道加价后终端价失去竞争力，本支作废", False),
    ],
    "growth": [
        ("漏斗", "当前获客、转化、复购哪一环是瓶颈？",
         "流量 / 转化 / 复购数据", "漏斗拆解",
         "若各环节均无显著瓶颈，本支作废", True),
        ("渠道", "各投放渠道的 ROI 与边际递减点在哪？",
         "分渠道投放与成交数据", "ROI 与边际分析",
         "若增量渠道 ROI 低于门槛，本支作废", False),
        ("内容", "哪类内容与卖点能带来增量？",
         "内容曝光 / 点击 / 成交数据", "内容归因",
         "若内容差异无法解释成交差异，本支作废", False),
        ("留存", "复购与 LTV 能否覆盖获客成本？",
         "复购与客单数据", "LTV / CAC 测算",
         "若 LTV 低于 CAC，本支作废", False),
    ],
    "supply": [
        ("需求", "各区域与渠道的需求分布、波动如何？",
         "订单 / 库存 / 区域销售数据", "需求分布与波动分析",
         "若需求波动超出仓网承受范围，本支作废", False),
        ("供给", "现有仓网、产能与产地能否覆盖？",
         "仓网与产能数据", "覆盖与缺口测算",
         "若关键区域无可用供给，本支作废", True),
        ("成本", "调拨、履约与库存成本怎么构成？",
         "物流报价 / 仓储费用", "总成本模型",
         "若调拨成本高于本地采购，本支作废", False),
        ("风险", "断货、积压与时效风险在什么条件下出现？",
         "历史断货 / 积压记录", "情景与压力测试",
         "若风险敞口无法通过库存策略覆盖，本支作废", False),
    ],
    "investment": [
        ("标的", "标的的基本面与增长质量如何？",
         "财报 / 经营数据 / 公开披露", "增长质量拆解",
         "若增长主要来自一次性因素，本支作废", False),
        ("估值", "当前估值与可比公司或交易相比贵还是便宜？",
         "估值数据 / 可比交易", "可比估值 + 情景估值",
         "若估值已透支最乐观情景，本支作废", True),
        ("协同", "与我方业务的协同与整合成本是什么？",
         "业务重叠 / 整合方案", "协同测算",
         "若协同收益无法覆盖整合成本，本支作废", False),
        ("风险", "下行情景与退出条件是什么？",
         "压力测试 / 历史回撤", "下行情景 + 退出路径",
         "若下行损失超过可承受范围，本支作废", False),
    ],
    "org": [
        ("现状", "当前组织与人效的瓶颈在哪？",
         "编制 / 人效 / 流失数据", "组织诊断",
         "若瓶颈不在组织而在业务模式，本支作废", False),
        ("目标", "目标组织形态与关键岗位是什么？",
         "战略目标 / 岗位画像", "目标组织设计",
         "若目标形态无法用现有人才市场补齐，本支作废", False),
        ("差距", "现有人才与目标的差距有多大？",
         "能力评估 / 绩效数据", "能力差距分析",
         "若差距可通过培训而非换人解决，本支作废", True),
        ("风险", "调整的成本、士气与合规风险是什么？",
         "人力成本 / 合规要求", "风险清单 + 成本测算",
         "若调整成本超过预算或触发合规红线，本支作废", False),
    ],
    "generic": [
        ("问题", "真正要判断的对象、范围与时间窗是什么？",
         "任务背景 / 现有材料", "问题界定",
         "若对象与范围仍无法唯一确定，本支作废", False),
        ("结构", "对象的构成、参与者与关键变量是什么？",
         "结构数据 / 参与者清单", "结构拆解",
         "若关键变量无法观测，本支作废", True),
        ("机制", "驱动与制约它的机制是什么？",
         "过程数据 / 访谈", "机制假设 + 对照",
         "若竞争解释无法排除，本支作废", False),
        ("边界", "结论在什么条件下不成立，有哪些反例？",
         "反例 / 异常样本 / 口径差异", "证伪检验",
         "若找不到可证伪条件，本支作废", False),
    ],
}

DEFAULT_ASSUMPTIONS = [
    ("A1", "数据口径：只用公开可核来源；查不到写进缺口，不把推断写成实测", "高"),
    ("A2", "区域口径：全国与目标省/市分开写，市县级数据缺失就明说", "高"),
    ("A3", "时间窗：默认最近一个完整年度，跨年对比写清基期", "中"),
    ("A4", "交付形态：HTML + PDF，正文每节带边界与证伪条件", "中"),
]

DEFAULT_CONFIRM = [
    ("C1", "上面 Q1..Qn 与问题树里，哪些必须答、哪些分支要提升？",
     "全部 must；critical branch 建议提升（--promote）"),
    ("C2", "拿不到的数据怎么办：写缺口，还是允许用代理指标推断？",
     "写缺口；推断必须标注"),
]

# 覆盖维度：问得全不全，用这六维检查，而不是无限追问。
# 2026-11-20 的个护 10 问里，「时间」和「边界」两维是空的——报告因此说不出
# "这个结论在什么条件下不成立"。
COVERAGE_DIMS = [
    ("规模", ("多少", "规模", "亿元", "占比", "增速", "%", "亿")),
    ("结构", ("有哪些", "构成", "细分", "品类", "结构")),
    ("主体", ("品牌", "玩家", "公司", "谁", "渠道", "经销商")),
    ("时间", ("周期", "多久", "同比", "趋势", "几周", "几个月", "期")),
    ("机制", ("怎么", "为什么", "如何", "机制", "驱动", "原因")),
    ("边界", ("在什么条件", "边界", "不成立", "反例", "例外", "风险", "前提")),
]

# 主语抽取：问句特征词之前的部分就是研究对象
_SUBJECT_CUT = re.compile(r"(有哪些|哪些|多少|多大|怎么|如何|为什么|什么|是否|能不能|可不可以|吗|呢)")
_SUBJECT_TAIL = re.compile(r"(这个方向|方向|下面|里面|之内|之中|而言|来说|的话)$")
# 抽出来的不是研究对象而是指令/动作时，退回中性主题，避免补问句读起来像废话
_SUBJECT_BAD = re.compile(r"(报告|建议|帮我|帮忙|请你|请|出个|写个|做个|一份|一下)")


def _clean_segment(s: str) -> str:
    """去掉句首口语前缀、句内口水词与标点，短问也要留下来。"""
    s = s.strip(" 　，,。;；？！?!")
    prev = None
    while prev != s:
        prev = s
        s = _LEAD_NOISE.sub("", s).lstrip(" 　，,。;；？！?!")
        s = _FILLER.sub("", s)
    return s


def _as_question(s: str) -> str:
    """只有像问句的片段才补问号；陈述句保持原样，不硬改成问题。"""
    if _Q_HINT.search(s) and not s.endswith(("？", "?")):
        return s + "？"
    return s


def _subject(intent: str) -> str:
    """从原话里抽研究对象（不含问词），用于补问句拼装。"""
    txt = _clean_segment(_NOISE.sub(" ", intent or ""))
    m = _SUBJECT_CUT.search(txt)
    if m:
        txt = txt[:m.start()]
    txt = txt.strip(" 　，,。;；？！?!")
    txt = re.sub(r"^在", "", txt)
    prev = None
    while prev != txt:
        prev = txt
        txt = _SUBJECT_TAIL.sub("", txt).strip(" 　，,。;；的")
    if len(txt) > 18:
        txt = txt[-18:]
    if not txt or _SUBJECT_BAD.search(txt):
        return "这个主题"
    return txt


def _decision_kind(intent: str) -> Tuple[str, List[str]]:
    """判决策类型：只按关键词命中数，不做语义猜测。"""
    text = str(intent or "")
    best, best_n, hits = "generic", 0, []
    for kind, keys in DECISION_KINDS:
        h = [k for k in keys if k in text]
        n = sum(text.count(k) for k in h)
        if n > best_n:
            best, best_n, hits = kind, n, h
    return best, hits


def _decision_frame(intent: str,
                    answers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """决策锚点：没有决定就不生成问题树，只问 4 个锚点问题。"""
    ans = answers or {}
    decision = str(ans.get("I1") or "").strip()
    success = str(ans.get("I3") or "").strip()
    non_goals = [x.strip() for x in re.split(r"[；;]", str(ans.get("I4") or ""))
                 if x.strip()]
    kind, hits = _decision_kind(intent)
    if decision:
        k2, h2 = _decision_kind(decision)
        if k2 != "generic":
            kind, hits = k2, h2
    detected = kind != "generic" or bool(decision)
    return {
        "kind": kind,
        "status": "detected" if detected else "needs_decision",
        "hits": hits,
        "decision": decision,
        "decider": "",
        "success": success,
        "non_goals": non_goals,
        "questions": [] if detected else [dict(x) for x in DECISION_QUESTIONS],
    }


def _branches_for(kind: str) -> List[Dict[str, Any]]:
    """按决策类型生成 3–5 支 MECE 问题树（提议态，不自动进正文）。"""
    rows = BRANCH_PLANS.get(kind) or BRANCH_PLANS["generic"]
    out = []
    for i, (name, q, data, method, falsifier, critical) in enumerate(
            rows[:MAX_BRANCHES], 1):
        out.append({
            "id": f"B{i}", "name": name, "question": q,
            "data": data, "method": method, "falsifier": falsifier,
            "critical": bool(critical), "promoted": False,
        })
    return out


def coverage_of(asks: List[Dict[str, Any]]) -> Dict[str, Any]:
    got: Dict[str, List[str]] = {name: [] for name, _ in COVERAGE_DIMS}
    for a in asks:
        t = str(a.get("text") or "")
        for name, keys in COVERAGE_DIMS:
            if any(k in t for k in keys):
                got[name].append(a["id"])
    return {"covered": {k: v for k, v in got.items() if v},
            "missing": [k for k, v in got.items() if not v]} 


def tier_of(asks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """必答 / 支撑 / 探索：节数由"判断"决定，不由问数决定。

    must  → 正文节（一问一节或合并）
    support → 并进必答那节（口径/对照），不单独成节
    explore → 进「延伸发现」固定节
    """
    out = []
    for a in asks:
        t = str(a.get("text") or "")
        tier = a.get("tier") or ("must" if a.get("must") else "support")
        if tier != "must" and any(k in t for k in ("为什么", "反常", "意外", "没想", "顺便")):
            tier = "explore"
        out.append({**a, "tier": tier})
    return out


def _segments(intent: str) -> List[str]:
    intent = _NOISE.sub(" ", intent or "")
    segs: List[str] = []
    for chunk in _SPLIT.split(intent):
        for s in _SEG_SEP.split(chunk or ""):
            s = _as_question(_clean_segment(s))
            # 旧版按 len>=6 过滤，把「规模多少」这类短问整条丢掉；
            # 现在只挡明显碎片，问句特征词在就保留。
            if len(s) >= 3 and (len(s) >= 6 or _Q_HINT.search(s)):
                segs.append(s)
    # 去掉被更长句包含的碎片（用户常重复问同一件事）
    out: List[str] = []
    for s in segs:
        if any(s != o and (s in o or o in s) and len(s) < len(o) for o in segs):
            continue
        if (_CONNECTIVE.match(s) and len(s) < 14
                and not _Q_HINT.search(s)):
            continue
        if s not in out:
            out.append(s)
    return out[:MAX_USER_ASKS]


def classify(text: str) -> str:
    for name, keys in TYPE_PATTERNS:
        if any(k in text for k in keys):
            return name
    return "判断型"


def _region(intent: str) -> str:
    # 2026-11-22 清理：不再内置具体地名（内蒙古/呼和浩特…），
    # 只认「全国」这个中性范围；具体区域由 clarify 追问用户确认。
    return "全国" if "全国" in (intent or "") else "未指定"


def _contextualize(seg: str, subject: str) -> str:
    """只给短问补研究对象；陈述句不动，避免「我们想进个护？」这种假问句。"""
    if (seg.endswith(("？", "?")) and subject and subject not in seg
            and len(seg) <= 13):
        return f"在「{subject}」中，{seg}"
    return seg


def draft(intent: str, answers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """一句话 → 澄清卡（不拆卡、不发卡）。

    结构：决策锚点 → 问题树（3–5 支 MECE）→ 原话问句。
    - 判不出决策时只给 4 个锚点问题，不凭空造问句；
    - 问题树是**提议态**（不自动进正文），由用户提升；
    - 覆盖检查只对原话问句计算，缺维只报告、不自动补。
    """
    asks = []
    subject = _subject(intent)
    for i, seg in enumerate(_segments(intent), 1):
        seg = _contextualize(seg, subject)
        typ = classify(seg)
        asks.append({
            "id": f"Q{i}", "text": seg, "type": typ,
            "must": i <= 5, "default_owner": (TYPE_HINT.get(typ) or ["r05"])[0],
            "origin": "原话",
        })
    if not asks:
        asks = [{"id": "Q1", "text": intent.strip() or "（意图为空）",
                 "type": "判断型", "must": True, "default_owner": "r05",
                 "origin": "原话"}]
    asks = tier_of(asks)
    frame = _decision_frame(intent, answers)
    branches = (_branches_for(frame["kind"])
                if frame["status"] == "detected" else [])
    cov = coverage_of(asks)
    return {
        "schema": SCHEMA,
        "intent": intent.strip(),
        "status": "draft",
        "created_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "decision_frame": frame,
        "understanding": {
            "goal": "把问题答成一份可下发、可回溯的报告（不是写一篇通稿）",
            "audience": "业务负责人",
            "deliverable": "HTML + PDF",
            "region": _region(intent),
            "scope": [a["text"] for a in asks],
            "out_of_scope": ["问题里没出现的品类/区域，不主动扩面"],
        },
        "asks": asks,
        # 问题树：must 之外的可选项，用户提升后才进正文
        "branches": branches,
        # 覆盖维度：只诊断原话问句；缺哪维，报告就会缺一类判断
        "coverage": cov,
        "assumptions": [{"id": i, "text": t, "risk": r}
                        for i, t, r in DEFAULT_ASSUMPTIONS],
        "confirm": [{"id": i, "ask": q, "default": d, "answer": None}
                    for i, q, d in DEFAULT_CONFIRM],
    }


def render_md(c: Dict[str, Any]) -> str:
    L = [f"# 澄清卡：{c.get('intent', '')}", ""]
    u = c.get("understanding") or {}
    L += ["## 我理解成什么", "",
          f"- 目标：{u.get('goal', '')}",
          f"- 受众：{u.get('audience', '')}",
          f"- 区域：{u.get('region', '')}",
          f"- 交付：{u.get('deliverable', '')}",
          f"- 不做：{'；'.join(u.get('out_of_scope') or [])}", ""]

    f = c.get("decision_frame") or {}
    L += ["## 决策锚点（没有决定，就没有好问题）", ""]
    if f.get("status") == "needs_decision":
        L.append("- 状态：**还没判出决策**。先回答下面 4 个问题（对应 intake），"
                 "再跑 `--refresh` 生成问题树：")
        for q in f.get("questions") or []:
            L.append(f"  - **{q['id']}** {q['ask']}（intake {q.get('intake_ref')}）")
    else:
        L += [f"- 决策类型：`{f.get('kind')}`",
              f"- 决策与拍板人：{f.get('decision') or '（待你补）'}",
              f"- 成功标准：{f.get('success') or '（待你补）'}",
              f"- 非目标：{'；'.join(f.get('non_goals') or []) or '（待你补）'}"]
    L.append("")

    L += ["## 我准备答哪几问（tier 决定去哪：must→正文 / support→并进正文 / explore→延伸发现）", "",
          "| # | 问题 | 类型 | tier | 必答 | 默认主责 | 来源 |", "|---|---|---|---|---|---|---|"]
    for a in c.get("asks") or []:
        L.append(f"| {a['id']} | {a['text']} | {a['type']} | {a.get('tier', '-')} | "
                 f"{'是' if a.get('must') else '否'} | {a.get('default_owner')} | "
                 f"{a.get('origin', '原话')} |")

    br = c.get("branches") or []
    if br:
        L += ["", "## 问题树（3–5 支 MECE；★=最可能推翻结论；提议态，不自动进正文）", "",
              "| # | 分支 | 要回答什么 | 需要的数据 | 方法 | 证伪条件 | 状态 |",
              "|---|---|---|---|---|---|---|"]
        for b in br:
            L.append(
                f"| {b['id']} | {b['name']}{' ★' if b.get('critical') else ''} | "
                f"{b['question']} | {b['data']} | {b['method']} | "
                f"{b['falsifier']} | {'已提升' if b.get('promoted') else '提议'} |")
        L += ["", "把某支提升为正文问句："
              "`report clarify --dir <项目> --promote B1,B2`；"
              "不提升就只按上面的 Q 问句拆卡。"]
    elif f.get("status") == "needs_decision":
        L += ["", "## 问题树", "", "- 暂无：先补决策锚点，再 `--refresh`。"]

    cov = c.get("coverage") or {}
    if cov:
        L += ["", "## 覆盖检查（只统计「原话问句」，缺维不自动补）", "",
              "- 已覆盖：" + ("；".join(f"{k}→{'、'.join(v)}"
                                       for k, v in (cov.get("covered") or {}).items()) or "无"),
              "- **缺**：" + ("、".join(cov.get("missing") or []) or "无")]
        if cov.get("missing"):
            L.append("  - 补法二选一：把覆盖该维的分支 `--promote`，或手改 `asks`；"
                     "也可以在 confirm 里明说「这维不做」")
    L += ["", "## 我默认假设了什么（不同意就改 assumptions）", ""]
    for a in c.get("assumptions") or []:
        L.append(f"- **{a['id']}**（风险 {a['risk']}）：{a['text']}")
    L += ["", "## 需要你拍的 3–5 件事（改 confirm[].answer）", ""]
    for x in c.get("confirm") or []:
        L.append(f"- **{x['id']}** {x['ask']}\n  - 默认：{x['default']}")
    L += ["", "---", "",
          "改完 `clarify.json` 后跑：`python guagua.py report clarify --dir <项目> --confirm`；",
          "然后 `report brief --dir <项目> --plan` 出「问题 → 角色」映射表。"]
    return "\n".join(L)


def _intake_answers(out_dir: str) -> Dict[str, str]:
    """若项目里已有 intake 答案，澄清卡直接复用，避免重复问 12 问。"""
    p = Path(out_dir) / "intake.json"
    try:
        doc = json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return {str(k): str(v) for k, v in (doc.get("answers") or {}).items()}


def _save(base: str, c: Dict[str, Any]) -> None:
    p = Path(base) / "clarify.json"
    p.write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")
    (Path(base) / "clarify.md").write_text(render_md(c), encoding="utf-8")


def _reopen(c: Dict[str, Any]) -> None:
    """内容变了就撤销旧确认，避免拿旧签字跑新问题。"""
    if c.get("status") == "confirmed":
        c["status"] = "draft"
        for k in ("confirmed_at", "confirmed_by", "user_said"):
            c.pop(k, None)


def write(intent: str, out_dir: str, force: bool = False) -> Dict[str, Any]:
    base = Path(out_dir)
    base.mkdir(parents=True, exist_ok=True)
    p = base / "clarify.json"
    if p.exists() and not force:
        return {"ok": False, "error": f"{p} 已存在；要重写加 --force",
                "hint": "已有澄清卡时，直接用 --confirm 确认，或 --force 重出"}
    c = draft(intent, _intake_answers(out_dir))
    _save(out_dir, c)
    return {"ok": True, "clarify": str(p), "asks": len(c["asks"]),
            "must": sum(1 for a in c["asks"] if a["must"]),
            "branches": len(c.get("branches") or []),
            "decision_frame": {"kind": c["decision_frame"]["kind"],
                               "status": c["decision_frame"]["status"]},
            "confirm": [{"id": x["id"], "ask": x["ask"], "default": x["default"]}
                        for x in c["confirm"]]}


def load(base: str) -> Dict[str, Any]:
    p = Path(base) / "clarify.json"
    if not p.is_file():
        raise FileNotFoundError(f"没有 {p}：先跑 `report clarify --intent … --out {base}`")
    return json.loads(p.read_text(encoding="utf-8-sig"))


def _next_qid(asks: List[Dict[str, Any]]) -> int:
    nums = []
    for a in asks:
        m = re.match(r"^Q(\d+)$", str(a.get("id") or ""))
        if m:
            nums.append(int(m.group(1)))
    return max(nums, default=0) + 1


def promote(base: str, ids: List[str]) -> Dict[str, Any]:
    """把问题树的某几支提升为正文问句（must）；这是唯一进正文的通道。"""
    c = load(base)
    branches = {str(b.get("id") or ""): b for b in c.get("branches") or []}
    asks = list(c.get("asks") or [])
    added, missing = [], []
    for raw in ids:
        bid = str(raw).strip().upper()
        b = branches.get(bid)
        if not b:
            missing.append(bid)
            continue
        if b.get("promoted"):
            continue
        n = _next_qid(asks)
        typ = classify(str(b.get("question") or ""))
        asks.append({
            "id": f"Q{n}", "text": b["question"], "type": typ, "must": True,
            "default_owner": (TYPE_HINT.get(typ) or ["r05"])[0],
            "origin": f"分支:{b.get('name')}", "tier": "must",
        })
        b["promoted"] = True
        added.append({"id": f"Q{n}", "branch": bid, "text": b["question"]})
    if missing:
        return {"ok": False, "error": f"没有这些分支：{', '.join(missing)}",
                "available": sorted(branches)}
    c["asks"] = asks
    c["coverage"] = coverage_of(asks)
    _reopen(c)
    _save(base, c)
    return {"ok": True, "promoted": added, "asks": len(asks),
            "must": sum(1 for a in asks if a.get("must")), "status": c["status"]}


def refresh(base: str) -> Dict[str, Any]:
    """按 intake 答案重算决策锚点与问题树；保留用户改过的 asks。"""
    c = load(base)
    fresh = draft(str(c.get("intent") or ""), _intake_answers(base))
    promoted = {str(a.get("origin") or "") for a in c.get("asks") or []}
    for b in fresh.get("branches") or []:
        b["promoted"] = f"分支:{b.get('name')}" in promoted
    c["decision_frame"] = fresh["decision_frame"]
    c["branches"] = fresh.get("branches") or []
    c["coverage"] = coverage_of(c.get("asks") or [])
    _reopen(c)
    _save(base, c)
    return {"ok": True, "decision": c["decision_frame"]["status"],
            "branches": len(c["branches"]), "asks": len(c.get("asks") or []),
            "status": c["status"]}


def confirm(base: str, by: str = "user", user_said: str = "") -> Dict[str, Any]:
    """把澄清卡标记为 confirmed（2026-11-22 起：必须有用户原话）。

    agent 自己确认、没有用户原话，一律拒；这样「R01 问、用户答」才是默认。
    """
    c = load(base)
    if str(by).lower() != "user":
        return {"ok": False, "error": "澄清卡只能由 user 确认；agent 不能代确认"}
    if len(str(user_said or "").strip()) < 6:
        return {"ok": False,
                "error": "缺用户原话：--user-said \"用户对目标的一句确认\""}
    c["status"] = "confirmed"
    c["confirmed_at"] = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    c["confirmed_by"] = "user"
    c["user_said"] = str(user_said).strip()
    p = Path(base) / "clarify.json"
    p.write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")
    unanswered = [x["id"] for x in c.get("confirm") or []
                  if not str(x.get("answer") or "").strip()]
    return {"ok": True, "clarify": str(p), "status": "confirmed",
            "unanswered_confirm": unanswered,
            "asks": len(c.get("asks") or []),
            "must": sum(1 for a in (c.get("asks") or []) if a.get("must"))}


def answer(base: str, pairs: List[str], by: str = "user",
           user_said: str = "") -> Dict[str, Any]:
    """会话里问完，把「C1=答案」交回来；写完即确认。

    这样 R01 在对话里问、用户在对话里答，答案仍然落进 clarify.json，
    后面验收按它对齐——不是"问完就忘了"。
    """
    c = load(base)
    known = {x["id"]: x for x in c.get("confirm") or []}
    bad = []
    for raw in pairs:
        if "=" not in raw:
            bad.append(f"{raw}（应为 C1=答案）")
            continue
        k, v = raw.split("=", 1)
        k = k.strip().upper()
        if k not in known:
            bad.append(f"{k} 不在澄清卡里（可选 {', '.join(known)}）")
            continue
        known[k]["answer"] = v.strip()
        known[k]["answered_by"] = "user" if str(by).lower() == "user" else "agent"
    if bad:
        return {"ok": False, "error": "答案格式不对", "problems": bad}
    p = Path(base) / "clarify.json"
    p.write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")
    res = confirm(base, by=by, user_said=user_said)
    res["answered"] = [k for k, v in known.items()
                       if str(v.get("answer") or "").strip()]
    return res
