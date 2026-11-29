# -*- coding: utf-8 -*-
"""S02 跨部门拆解 —— 能力域 2。

整合自 gsd-core 任务卡模板 + wshobson/agents 任务分解 + 编排协议。
核心主张：编排器必须瘦；一个文件/一个职能只有一个 owner；一切带终止条件。
  taskcard  任务卡六段门禁（单一主责 + 接口契约 + 明确不做）
  wave      依赖图波次编排（循环检测 + 波次划分 + 深度上限）
  route     路由判定（意图→角色信号矩阵，2+ 信号上 boardroom）
"""
from __future__ import annotations

import re
from typing import Any, Dict, List

from . import _common as c

NAME = "decompose"
DESC = "跨部门拆解：taskcard/wave/route"

EXAMPLES = [
    "decompose taskcard --input examples/taskcard.json",
    "decompose wave --input wave.json",
    "decompose route --input route.json",
]
RETURNS = {
    "ok": "门禁是否全部通过",
    "checks": "list[{ok, msg, dim, sev}]：逐条判据",
    "sections": "（仅 taskcard）六段字段清单",
    "owner": "（仅 taskcard）唯一主责；非单一 owner 时为 null",
    "wave_count": "（仅 wave）波次数量",
    "waves": "（仅 wave）list[list[task_id]]，按依赖分层",
    "cycle": "（仅 wave）检测到的依赖环；无环为空列表",
    "matched": "（仅 route）list[{role, hits}]，按命中数降序",
    "roles": "（仅 route）命中的角色 id 列表",
    "boardroom": "（仅 route）≥2 个角色命中时为 True",
    "next": "（仅 route）下一步：boardroom / 主责角色 / 六问澄清先行",
}
NOT_FOR = [
    "判断决策本身该不该做、可逆性如何 → 用 decide；本技能只拆活不拍板",
    "实际执行拆出来的任务（分析/开发/设计）→ 按 route 结果交给 r02-r20 对应角色",
    "统计口径与数据计算 → 用 r06，R01 不代做执行层分析",
]

# 信号 → 角色：编排器 plan 与 decompose route 共用的唯一事实来源。
# 顺序即同分时的主责优先级（CEO 视角：先战略/运营，再专业域，最后平台域）。
ROUTE_MATRIX: List[tuple] = [
    (("战略", "方向", "决策", "公司", "治理", "strategy", "vision"), "r01"),
    (("排期", "排布", "SOP", "流程", "交接", "复盘", "项目群"), "r02"),
    (("合规", "税务", "审计", "隐私", "合同", "财务红线", "risk",
      "burn", "runway", "fundraise", "现金流", "融资", "预算"), "r03"),
    (("验收", "评审", "挑刺", "review", "pass/fail", "质量门"), "r04"),
    (("研究", "市场", "竞品", "行业", "规模", "research", "market", "TAM"), "r05"),
    (("数据", "分析", "指标", "趋势", "漏斗", "统计", "日报", "analytics",
      "经营", "GMV", "营收", "环比", "同比", "诊断"), "r06"),
    (("产品", "PRD", "需求", "路线图", "backlog", "用户故事", "优先级"), "r07"),
    (("MVP", "原型", "落地页", "H5", "跨端", "demo app"), "r08"),
    (("代码", "开发", "Bug", "接口", "部署", "CI", "后端", "前端",
      "engineer", "工程"), "r09"),
    (("设计", "UI", "VI", "海报", "图片", "视频", "音频", "logo", "视觉"), "r10"),
    (("文案", "文章", "内容", "软文", "多平台", "翻译", "copy"), "r11"),
    (("获客", "投放", "增长", "冷启动", "CRO", "ASO", "K因子", "转化"), "r12"),
    (("客户", "CRM", "客服", "商机", "VOC", "NPS", "续约"), "r13"),
    (("订单", "支付", "账单", "签约", "预约", "订阅", "电商", "stripe"), "r14"),
    (("采购", "库存", "供应商", "履约", "ERP", "仓储"), "r15"),
    (("招聘", "考勤", "休假", "绩效", "薪酬", "人事", "HR"), "r16"),
    (("自动化", "集成", "webhook", "n8n", "工作流", "API对接"), "r17"),
    (("数仓", "ELT", "管道", "dbt", "airflow", "同步", "数据质量"), "r18"),
    (("模型", "实验", "MLflow", "评估", "训练", "A/B", "ML"), "r19"),
    (("监控", "告警", "备份", "恢复", "状态页", "SRE", "uptime"), "r20"),
]

_ASCII_KEYWORD = re.compile(r"^[A-Za-z0-9][A-Za-z0-9/._ +-]*$")


def keyword_hits(intent: str, keyword: str) -> bool:
    """英文关键词按词边界匹配，避免 UI 命中 build、CI 命中 social 之类的误路由。"""
    low = intent.lower()
    kw = keyword.lower()
    if _ASCII_KEYWORD.match(keyword):
        return re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", low) is not None
    return kw in low


def _ck(ok: bool, msg: str, dim: str = "", sev: str = "") -> Dict[str, Any]:
    return {"ok": ok, "msg": msg, "dim": dim,
            "sev": sev or ("OK" if ok else "BLOCKER")}


def add_parser(sp) -> None:
    p = sp.add_parser(NAME, help=DESC)
    act = p.add_subparsers(dest="action", required=True)
    for a, h in (("taskcard", "任务卡六段门禁（单一主责）"),
                 ("wave", "依赖图波次编排 + 循环检测"),
                 ("route", "意图→角色路由判定")):
        ap = act.add_parser(a, help=h)
        ap.add_argument("--input", required=True)


def run(args) -> Dict[str, Any]:
    data = c.load_json(args.input)
    fn = {"taskcard": _validate_taskcard, "wave": _wave,
          "route": _route}[args.action]
    return fn(data)


# --------------------------------------------------------------------------- #
def _validate_taskcard(data: Any) -> Dict[str, Any]:
    t = c.load_thresholds()["decompose"]
    checks: List[Dict[str, Any]] = []
    if not isinstance(data, dict):
        return {"ok": False, "checks": [_ck(False, "必须是 JSON 对象", "structure")]}

    for sec in t["taskcard_sections"]:
        present = bool(data.get(sec))
        checks.append(_ck(present, f"任务卡含 {sec}", f"taskcard.{sec}"))

    owners = data.get("owners") or []
    checks.append(_ck(len(owners) == 1,
                      "单一主责 DRI（一个职能一个 owner，「共同负责」=没人负责）",
                      "taskcard.dri"))

    reqs = data.get("requirements") or []
    checks.append(_ck(len(reqs) >= t["requirements_min"],
                      f"具体交付 ≥{t['requirements_min']} 项", "taskcard.requirements"))

    acc = data.get("acceptance") or []
    checks.append(_ck(len(acc) >= t["acceptance_min"],
                      f"可验证验收准则 ≥{t['acceptance_min']} 条", "taskcard.acceptance"))

    iface = data.get("interface_contract") or {}
    checks.append(_ck(bool(iface.get("exports")) or bool(iface.get("imports")),
                      "接口契约声明 导出/导入", "taskcard.interface"))

    ok = all(x["ok"] for x in checks)
    return {"ok": ok, "sections": t["taskcard_sections"],
            "owner": owners[0] if len(owners) == 1 else None, "checks": checks}


def _wave(data: Any) -> Dict[str, Any]:
    """依赖图波次编排：无依赖→第 1 波并行；依赖前波→下一波。
    硬规则：检测循环（有环 BLOCKER）；深度超上限 BLOCKER。"""
    t = c.load_thresholds()["decompose"]
    checks: List[Dict[str, Any]] = []
    if not isinstance(data, dict):
        return {"ok": False, "checks": [_ck(False, "必须是 JSON 对象", "structure")]}
    tasks = data.get("tasks") or []
    by_id = {t_.get("id"): t_ for t_ in tasks if isinstance(t_, dict)}

    # 循环检测（DFS 三色标记）
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {tid: WHITE for tid in by_id}
    cycle: List[str] = []

    def dfs(tid: str, path: List[str]):
        color[tid] = GRAY
        for dep in (by_id.get(tid, {}).get("blockedBy") or []):
            if dep not in by_id:
                continue
            if color[dep] == GRAY:
                cycle.extend(path + [tid, dep])
            elif color[dep] == WHITE:
                dfs(dep, path + [tid])
        color[tid] = BLACK

    for tid in by_id:
        if color[tid] == WHITE:
            dfs(tid, [])

    checks.append(_ck(not cycle,
                      f"依赖图无循环" + (f"（检测到环: {cycle[:4]}）" if cycle else ""),
                      "wave.cycle", "" if not cycle else "CRITICAL"))

    # 波次划分（拓扑分层）
    waves: List[List[str]] = []
    placed: set = set()
    remaining = set(by_id)
    while remaining and not cycle:
        ready = sorted(tid for tid in remaining
                       if all(d in placed for d in (by_id[tid].get("blockedBy") or [])
                              if d in by_id))
        if not ready:
            break
        waves.append(ready)
        placed |= set(ready)
        remaining -= set(ready)

    depth = len(waves)
    checks.append(_ck(depth <= t["max_wave_depth"],
                      f"依赖链深度 {depth} ≤ 上限 {t['max_wave_depth']}",
                      "wave.depth"))

    # 每任务一个 owner
    no_owner = [tid for tid, t_ in by_id.items() if not t_.get("owner")]
    checks.append(_ck(not no_owner, "每任务有单一 owner",
                      "wave.owner"))

    ok = all(x["ok"] for x in checks)
    return {"ok": ok, "wave_count": depth,
            "waves": waves, "cycle": cycle, "checks": checks}


def _route(data: Any) -> Dict[str, Any]:
    """路由判定：意图→命中角色；2+ 角色信号→boardroom；无法命中→六问先行。"""
    checks: List[Dict[str, Any]] = []
    if not isinstance(data, dict):
        return {"ok": False, "checks": [_ck(False, "必须是 JSON 对象", "structure")]}
    intent = str(data.get("intent", ""))

    matched = []
    for kws, rid in ROUTE_MATRIX:
        hits = sum(1 for k in kws if keyword_hits(intent, k))
        if hits > 0:
            matched.append({"role": rid, "hits": hits})
    matched.sort(key=lambda x: -x["hits"])

    roles = [m["role"] for m in matched]
    boardroom = len(roles) >= 2
    if roles:
        checks.append(_ck(True, f"命中角色 {roles[:3]}", "route.match"))
        checks.append(_ck(True,
                          "boardroom" if boardroom else f"主责 {roles[0]}",
                          "route.dispatch"))
    else:
        checks.append(_ck(False, "无法命中任何角色 → 先六问澄清再路由",
                          "route.match"))

    ok = all(x["ok"] for x in checks)
    return {"ok": ok, "matched": matched, "roles": roles,
            "boardroom": boardroom,
            "next": ("boardroom" if boardroom else
                     (roles[0] if roles else "六问澄清先行")),
            "checks": checks}
