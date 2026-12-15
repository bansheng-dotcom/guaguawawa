# -*- coding: utf-8 -*-
"""按域加载知识包：索引 + 方法（按意图选择）+ 成品 + 误用，带字符预算。

用法：
    from shared.knowledge_pack import load
    pack = load("analysis", intent="抖音Q3为什么下滑", budget_chars=12000)
    pack["text"]      # 可直接拼进 system prompt
    pack["sources"]   # [{path, chars, sha}]，便于审计

命令行自检：
    python -m shared.knowledge_pack analysis --intent "渠道下滑归因"
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE = ROOT / "knowledge"

# 意图关键词 → 方法文件名（与各域 _index.md 的"加载建议"保持一致）
DOMAIN_ROUTES: Dict[str, Dict[str, List[str]]] = {
    "analysis": {
        "01": ["下滑", "下降", "上涨", "涨了", "跌", "贡献", "驱动", "拆解", "归因"],
        "02": ["同比", "环比", "对比", "可比", "口径", "行业"],
        "03": ["预算", "目标", "缺口", "差异", "KPI", "达成"],
        "04": ["单店", "单客", "毛利", "回本", "盈亏", "LTV", "CAC", "单位经济"],
        "05": ["复购", "留存", "队列", "流失", "活跃", "cohort"],
        "06": ["为什么", "导致", "因果", "效果", "政策", "干预", "实验"],
    },
    "research": {
        "01": ["市场规模", "空间", "天花板", "TAM", "SAM", "SOM", "多大"],
        "02": ["竞争", "份额", "对手", "壁垒", "格局", "集中度", "五力"],
        "03": ["数据", "来源", "可信", "引用", "口径", "统计"],
        "04": ["要不要进", "值不值得", "假设", "战略", "机会", "验证"],
        "05": ["预测", "未来", "情景", "敏感性", "悲观", "乐观"],
        "06": ["结论", "洞察", "汇报", "建议", "怎么写"],
    },
    "content": {
        "01": ["选题", "写什么", "角度", "值不值得写", "选题会"],
        "02": ["标题", "开头", "结构", "钩子", "太长", "没人看"],
        "03": ["文案", "卖点", "话术", "详情页", "种草"],
        "04": ["小红书", "公众号", "短视频", "抖音", "改写", "分发"],
        "05": ["合规", "违规", "广告法", "禁用词", "能不能说"],
        "06": ["效果", "阅读", "互动", "转化", "复盘"],
    },
    "commerce": {
        "01": ["流量", "转化", "漏斗", "不涨", "点击", "加购"],
        "02": ["促销", "打折", "价格", "毛利", "满减", "大促"],
        "03": ["爆款", "上新", "品类", "连带", "商品结构"],
        "04": ["库存", "压货", "缺货", "周转", "售罄"],
        "05": ["平台规则", "限流", "店铺", "淘宝", "天猫", "京东"],
        "06": ["赚不赚钱", "单均", "履约成本", "退货", "扣点"],
    },
    "supply": {
        "01": ["备货", "预测", "卖多少", "需求"],
        "02": ["安全库存", "补货点", "订货", "批量"],
        "03": ["供应商", "采购", "比价", "账期", "谈判"],
        "04": ["仓库", "发货", "时效", "履约", "分仓"],
        "05": ["到岸", "关税", "运费", "总成本", "进口"],
        "06": ["断供", "风险", "替代", "韧性", "应急"],
    },
    "review": {
        "01": ["证据", "来源", "可追溯", "引用"],
        "02": ["逻辑", "论证", "跳步", "因果", "站不住"],
        "03": ["一致", "单位", "对账", "自洽", "口径"],
        "04": ["合规", "违规", "红线", "广告法", "能不能发"],
        "05": ["打分", "评分", "通过标准", "rubric"],
        "06": ["意见", "怎么改", "评审", "审一下"],
    },
}

# 2026-11-29：methods 07–12 路由（与各域 _index.md 的「加载建议」一一对应）
_ROUTES_EXT: Dict[str, Dict[str, List[str]]] = {
    "analysis": {
        "07": ["北极星", "指标体系", "护栏指标", "指标树", "OSM"],
        "08": ["同店", "like-for-like", "可比增长", "新老店", "闭店口径"],
        "09": ["价格弹性", "促销增量", "促销基线", "前置购买", "净增量"],
        "10": ["异常检测", "断点", "变点", "告警分级", "STL"],
        "11": ["滚动预测", "预算编制", "3+9", "预测偏差", "承诺与展望"],
        "12": ["归因模型", "MTA", "MMM", "增量实验", "渠道贡献"],
    },
    "research": {
        "07": ["用户访谈", "JTBD", "用户痛点", "样本饱和", "需求证据"],
        "08": ["自下而上", "单位测算", "双路径互校", "单价×人群", "驱动树"],
        "09": ["进入模式", "自建并购", "决策矩阵", "可逆性", "试点路径"],
        "10": ["利润池", "价值链", "价值捕获", "议价力", "利润迁移"],
        "11": ["政策扫描", "监管准入", "牌照", "合规风险", "过渡期"],
        "12": ["技术成熟度", "TRL", "采用曲线", "跨越鸿沟", "邻接扩张"],
    },
    "content": {
        "07": ["内容矩阵", "栏目化", "pillar", "常青", "复用"],
        "08": ["SEO", "搜索意图", "关键词聚类", "摘要", "内容意图匹配"],
        "09": ["私域", "社群", "分层触达", "流失预警", "活动配比"],
        "10": ["达人", "选号", "粉丝画像", "坑位", "ROAS"],
        "11": ["A/B", "标题测试", "封面测试", "最小可测差异", "多臂"],
        "12": ["UGC", "口碑", "负面", "激励合规", "素材沉淀"],
    },
    "commerce": {
        "07": ["直播", "达播", "坑位", "佣金", "净GMV"],
        "08": ["会员分层", "RFM", "召回成本", "LTV", "复购周期"],
        "09": ["大促", "预热", "返场", "备货", "活动回落"],
        "10": ["价格带", "锚点", "价格阶梯", "空档", "品类结构"],
        "11": ["搜索流量", "推荐场域", "货架场", "内容场", "关键词"],
        "12": ["评分", "DSR", "退货原因", "差评", "售后成本"],
    },
    "supply": {
        "07": ["供应商评分", "供应商分级", "供应商", "分级", "QCDS", "配额", "供应商淘汰"],
        "08": ["多级库存", "VMI", "寄售", "牛鞭效应", "多级安全库存"],
        "09": ["S&OP", "产销协同", "需求共识", "共识偏差", "缺口"],
        "10": ["计费重", "体积重", "抛比", "运费分摊", "到仓到门"],
        "11": ["should-cost", "成本拆解", "BATNA", "让步阶梯", "TCO"],
        "12": ["效期预警", "临期", "呆滞", "折价调拨", "报废"],
    },
    "review": {
        "07": ["p值", "p 值", "置信区间", "多重比较", "功效", "显著"],
        "08": ["图表", "截断纵轴", "双轴", "误差棒", "3D"],
        "09": ["代表性", "幸存者偏差", "无应答", "加权", "选择偏差"],
        "10": ["diff", "改了什么", "口径变更", "结论漂移", "版本对比"],
        "11": ["抽检", "覆盖率", "分层抽样", "逃逸率", "通过率"],
        "12": ["整改", "复审", "关闭门槛", "复发", "根因是否消除"],
    },
}
for _d, _m in _ROUTES_EXT.items():
    DOMAIN_ROUTES.setdefault(_d, {}).update(_m)

# 2026-11-30：新增 4 个域（product / engineering / operations / service）+ 旧 6 域的 13–16 篇
_ROUTES_EXT2: Dict[str, Dict[str, List[str]]] = {
    "analysis": {
        "13": ["成本", "毛利率", "毛利桥", "降本", "边际贡献"],
        "14": ["现金流", "现金转换周期", "应收", "应付", "存货周转", "账期"],
        "15": ["A/B", "AB测试", "样本量", "最小可检测", "多重比较", "peeking"],
        "16": ["预测准确", "MAPE", "MASE", "回测", "过拟合"],
    },
    "research": {
        "13": ["生命周期", "渗透率", "拐点", "成熟期", "衰退"],
        "14": ["区域市场", "城市分级", "城市", "聚类", "可达性"],
        "15": ["渠道结构", "经销", "分销", "加价率", "动销"],
        "16": ["定价研究", "支付意愿", "Van Westendorp", "联合分析", "价格测试"],
    },
    "content": {
        "13": ["品牌叙事", "定位句", "品牌一致性", "换叙事"],
        "14": ["危机公关", "舆情", "声明", "道歉"],
        "15": ["医疗文案", "保健", "金融", "教育", "功效", "宣称", "审稿"],
        "16": ["直播话术", "短视频脚本", "钩子", "分镜", "异议处理"],
    },
    "commerce": {
        "13": ["上新节奏", "装修", "详情页", "评价积累", "活动报名"],
        "14": ["询单", "客服", "议价", "响应时长"],
        "15": ["跨境", "站点", "关税", "本地化", "海外"],
        "16": ["组合装", "赠品", "连带率", "客单价"],
    },
    "supply": {
        "13": ["产能", "排产", "瓶颈工序", "换线", "交期"],
        "14": ["来料检验", "AQL", "抽检", "不良率", "批次追溯"],
        "15": ["进出口", "报关", "贸易术语", "归类", "查验", "单证"],
        "16": ["冷藏运输", "温控", "断链", "超温"],
    },
    "review": {
        "13": ["勾稽", "三表", "财报", "利润与现金流", "异常科目"],
        "14": ["合同", "条款", "违约", "知识产权", "争议解决"],
        "15": ["隐私", "个人信息", "数据合规", "跨境传输", "脱敏"],
        "16": ["模型评审", "算法", "数据泄漏", "上线监控"],
    },
    "product": {
        "01": ["需求发现", "用户访谈", "真需求", "场景", "用户要什么"],
        "02": ["优先级", "先做哪个", "RICE", "Kano", "价值成本"],
        "03": ["PRD", "需求文档", "验收标准", "范围", "埋点"],
        "04": ["MVP", "最小可验证", "关键假设", "切片"],
        "05": ["可用性", "易用", "用户测试", "任务完成"],
        "06": ["灰度", "放量", "回滚", "迭代节奏", "上线"],
        "07": ["分群", "JTBD", "待办任务", "用户分层"],
        "08": ["竞品拆解", "对标", "功能对比"],
        "09": ["信息架构", "导航", "卡片分类", "命名"],
        "10": ["设计系统", "组件", "token", "一致性"],
        "11": ["无障碍", "可访问性", "对比度", "读屏"],
        "12": ["激活", "留存", "漏斗", "北极星", "DAU"],
    },
    "engineering": {
        "01": ["架构决策", "选型", "ADR", "技术方案"],
        "02": ["数据契约", "schema", "字段语义", "兼容"],
        "03": ["测试策略", "覆盖率", "单测", "集成测试", "E2E"],
        "04": ["发布", "回滚", "特性开关", "数据迁移"],
        "05": ["技术债", "重构", "偿还", "遗留系统"],
        "06": ["可观测", "日志", "监控", "告警", "追踪"],
        "07": ["数仓", "ODS", "DWD", "分层", "维度建模"],
        "08": ["指标一致", "口径", "指标注册", "对账"],
        "09": ["模型评估", "AUC", "校准", "漂移"],
        "10": ["实验平台", "分流", "SRM", "随机化单元"],
        "11": ["代码评审", "PR", "MR", "review"],
        "12": ["容量", "压测", "性能", "瓶颈"],
    },
    "operations": {
        "01": ["SOP", "流程设计", "审批", "交接"],
        "02": ["排期", "产能", "瓶颈", "排队", "加班"],
        "03": ["OKR", "关键结果", "季度", "目标对齐"],
        "04": ["组织", "编制", "汇报跨度", "职责"],
        "05": ["绩效", "评级", "反馈", "考核"],
        "06": ["招聘", "漏斗", "到岗", "offer"],
        "07": ["自动化", "RPA", "该不该自动化", "TCO"],
        "08": ["SLO", "值班", "oncall", "错误预算"],
        "09": ["复盘", "事故", "根因", "postmortem"],
        "10": ["外包", "供应商协同", "验收", "退出"],
        "11": ["审计", "内控", "职责分离", "留痕"],
        "12": ["变更管理", "变更分级", "变更失败率"],
    },
    "service": {
        "01": ["健康分", "健康度", "客户分级"],
        "02": ["流失", "预警", "续约风险"],
        "03": ["续约", "到期", "谈判", "折扣"],
        "04": ["VOC", "客户之声", "反馈", "投诉"],
        "05": ["SLA", "响应时限", "解决时限", "服务等级"],
        "06": ["成功计划", "QBR", "价值证明"],
        "07": ["上手", "激活", "TTV", "onboarding"],
        "08": ["增购", "交叉销售", "扩张", "NRR"],
        "09": ["工单", "支持分层", "积压", "优先级"],
        "10": ["NPS", "CSAT", "满意度", "问卷"],
        "11": ["升级", "危机", "P1", "舆情"],
        "12": ["服务分层", "服务成本", "放弃客户"],
    },
}
for _d, _m in _ROUTES_EXT2.items():
    DOMAIN_ROUTES.setdefault(_d, {}).update(_m)

# 2026-11-30 第二批：新 4 域的 13–16 篇（十域齐平 16 篇）
_ROUTES_EXT3: Dict[str, Dict[str, List[str]]] = {
    "product": {
        "13": ["路线图", "版本规划", "Now/Next/Later", "依赖与容量", "承诺"],
        "14": ["定价", "打包", "三档", "价值度量", "老客保护"],
        "15": ["增长循环", "激活", "AARRR", "K因子", "留存复利"],
        "16": ["研究运营", "样本库", "洞察库", "洞察复用"],
    },
    "engineering": {
        "13": ["安全", "威胁建模", "STRIDE", "最小权限", "密钥管理"],
        "14": ["成本优化", "成本", "降本", "单位成本", "成本归集", "闲置资源", "预留与弹性"],
        "15": ["迁移", "切换", "双写", "影子流量", "回滚窗口"],
        "16": ["接口设计", "契约优先", "幂等", "限流", "错误码", "版本兼容"],
    },
    "operations": {
        "13": ["汇报", "董事会", "一页结论", "决策请求", "坏消息"],
        "14": ["预算", "费用", "超支", "零基", "削减"],
        "15": ["跨团队", "RACI", "依赖管理", "升级机制"],
        "16": ["交接", "知识留存", "单点依赖", "离职风险", "文档分层"],
    },
    "service": {
        "13": ["自助服务", "知识库", "工单削减", "命中率", "失效检测"],
        "14": ["转介绍", "推荐计划", "口碑", "推荐激励"],
        "15": ["生命周期触达", "触达频次", "退订", "打扰"],
        "16": ["cost-to-serve", "服务成本", "投入产出", "服务分层投入"],
    },
}
for _d, _m in _ROUTES_EXT3.items():
    DOMAIN_ROUTES.setdefault(_d, {}).update(_m)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


def list_domains() -> List[str]:
    if not KNOWLEDGE.is_dir():
        return []
    return sorted(p.name for p in KNOWLEDGE.iterdir()
                  if p.is_dir() and (p / "_index.md").is_file())


def _pick_methods(domain: str, intent: str) -> List[Path]:
    mdir = KNOWLEDGE / domain / "methods"
    if not mdir.is_dir():
        return []
    files = sorted(p for p in mdir.glob("*.md"))
    routes = DOMAIN_ROUTES.get(domain, {})
    low = str(intent or "").lower()
    hit = [p for p in files
           if any(k.lower() in low for k in routes.get(p.name[:2], []))]
    if hit:
        return hit
    return files


def _artifact_desc(base: Path, kind: str) -> Dict[str, str]:
    """从 _index.md 的文件清单里抽 golden/misuse 的「何时加载 + 一句话」。"""
    out: Dict[str, str] = {}
    idx = base / "_index.md"
    if not idx.is_file():
        return out
    pat = re.compile(r"\|\s*`" + kind + r"/([^`]+)`\s*\|([^|]*)\|([^|]*)\|")
    for m in pat.finditer(idx.read_text(encoding="utf-8-sig")):
        out[m.group(1)] = (m.group(2) + " " + m.group(3)).strip()
    return out


def _pick_artifacts(base: Path, kind: str, intent: str,
                    limit: int = 2) -> List[Path]:
    """按意图挑 golden/misuse：每域超过 1 篇后，按文件名顺序会永远只给 01。"""
    files = sorted(base.glob(kind + "/*.md"))
    if len(files) <= 1:
        return files
    desc = _artifact_desc(base, kind)
    low = str(intent or "")
    grams = {low[i:j] for i in range(len(low))
             for j in (i + 2, i + 3, i + 4) if j <= len(low)}
    ranked = []
    for p in files:
        text = desc.get(p.name, "")
        ranked.append((-sum(1 for g in grams if g in text), p.name, p))
    ranked.sort(key=lambda x: (x[0], x[1]))
    return [p for _s, _n, p in ranked[:limit]]


def load(domain: str, intent: str = "", budget_chars: int = 18000,
         include_methods: bool = True) -> Dict[str, Any]:
    """加载一个域的知识包；超出预算时按顺序截断并标记 truncated。"""
    base = KNOWLEDGE / domain
    if not (base / "_index.md").is_file():
        return {"domain": domain, "text": "", "sources": [],
                "error": f"域 {domain} 不存在或缺少 _index.md",
                "truncated": False, "chars": 0}

    parts: List[str] = []
    sources: List[Dict[str, Any]] = []
    used = 0

    def add(path: Path, cap: Optional[int] = None) -> bool:
        nonlocal used
        text = path.read_text(encoding="utf-8-sig").strip()
        if not text:
            return True
        limit = budget_chars if cap is None else min(budget_chars, cap)
        if used + len(text) > limit and parts:
            return False
        parts.append(text)
        used += len(text)
        sources.append({"path": str(path.relative_to(ROOT)).replace("\\", "/"),
                        "chars": len(text), "sha": _sha(text)})
        return True

    add(base / "_index.md")

    # 口径永远优先（若存在）
    if (base / "caliber.md").is_file():
        add(base / "caliber.md")

    gold = _pick_artifacts(base, "golden", intent, limit=1)
    misuse = _pick_artifacts(base, "misuse", intent, limit=1)
    # 给范文与误用预留额度：方法篇一多就会把预算吃光，样例永远轮不上
    reserve = 0
    for p in gold + misuse:
        reserve += len(p.read_text(encoding="utf-8-sig").strip())
    reserve = min(reserve, int(budget_chars * 0.55))

    if include_methods:
        cap = budget_chars - reserve
        for p in _pick_methods(domain, intent):
            if not add(p, cap):
                break

    # 顺序：方法 → 范文 → 误用（可读顺序），预算已按此预留
    for p in gold + misuse:
        add(p)

    return {
        "domain": domain,
        "intent": intent,
        "text": "\n\n---\n\n".join(parts),
        "sources": sources,
        "chars": used,
        "budget_chars": budget_chars,
        "truncated": used >= budget_chars,
    }


def render(domain: str, intent: str = "", budget_chars: int = 12000) -> str:
    pack = load(domain, intent, budget_chars)
    head = f"# {domain} 知识域（{len(pack['sources'])} 份，{pack['chars']} 字）"
    return head + "\n\n" + pack["text"]


def main() -> int:
    ap = argparse.ArgumentParser(description="按域加载知识包")
    ap.add_argument("domain", nargs="?", default=None, help="域名称；留空列目录")
    ap.add_argument("--intent", default="", help="意图描述，用于选方法")
    ap.add_argument("--budget", type=int, default=12000, help="字符预算")
    ap.add_argument("--list", action="store_true", help="列出可用域")
    ap.add_argument("--json", action="store_true", help="输出统计而非正文")
    a = ap.parse_args()
    if a.list or not a.domain:
        print(json.dumps(list_domains(), ensure_ascii=False))
        return 0
    pack = load(a.domain, a.intent, a.budget)
    if a.json:
        print(json.dumps({k: v for k, v in pack.items() if k != "text"},
                         ensure_ascii=False, indent=2))
        return 0 if not pack.get("error") else 1
    print(render(a.domain, a.intent, a.budget))
    return 0 if not pack.get("error") else 1


if __name__ == "__main__":
    raise SystemExit(main())
