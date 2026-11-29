# -*- coding: utf-8 -*-
"""engines/spec_ledger.py - [L04] 领域账本层：CSM_SPEC 规格账本动态加载与校验引擎。

对标开源标杆：
- Gainsight / Vitally 客户成功语义模型
- dbt Semantic Layer 单一信任源 (SSOT) 规范 (Stars > 15k)

核心职责：
1. 动态加载并解析 CSM_SPEC.md 单一信任源；
2. 提取北极星指标、4维健康度权重与 8 维发布硬门禁；
3. 执行工件/策略合规校验并导出标准 JSON 规范。

路径定位 / 文件读取 / 回退装载 / 深拷贝由
`shared.engines.spec_ledger.SpecLedgerCore` 承载；本文件只保留原类名、原方法
签名与客户成功领域门禁规则。
"""
from __future__ import annotations

import os
import re
import sys
from typing import Any, Dict, List, Optional

_HERE = os.path.dirname(os.path.abspath(__file__))
_PARENT = os.path.dirname(_HERE)
SPEC_PATH = os.path.join(_PARENT, "CSM_SPEC.md")

for _p in (_HERE, _PARENT, os.path.dirname(_PARENT)):
    if _p not in sys.path:
        sys.path.append(_p)

from shared.engines.spec_ledger import SpecLedgerCore  # noqa: E402


class SpecLedger(SpecLedgerCore):
    """客户成功领域规格账本解析与合规门禁引擎。"""

    ROLE = "r13-wakecheng-csm"
    SPEC_NAME = "CSM_SPEC.md"

    SPEC_DATA: Dict[str, Any] = {
        "version": "v11.0",
        "spec_name": "CSM_SPEC.md",
        "north_star": {
            "GRR": {"target": 0.90, "name": "Gross Revenue Retention", "desc": "金额留存率 >= 90%"},
            "NRR": {"target": 1.15, "name": "Net Revenue Retention", "desc": "净金额留存率 >= 115%"},
            "AHS": {"target": 75.0, "name": "Portfolio Health Score", "desc": "整体客户健康均分 >= 75"},
            "NPS": {"target": 30.0, "name": "Net Promoter Score", "desc": "净推荐值 >= +30"},
        },
        "health_weights": {
            "usage": 30.0,
            "quality": 25.0,
            "relationship": 25.0,
            "commercial": 20.0,
        },
        "gates": {
            "GATE-01": {"name": "support_first_response_max_minutes", "threshold": 240.0, "unit": "min"},
            "GATE-02": {"name": "support_resolution_max_hours", "threshold": 48.0, "unit": "hour"},
            "GATE-03": {"name": "ticket_reopen_rate_max", "threshold": 0.15, "unit": "ratio"},
            "GATE-04": {"name": "commitment_overdue_grace_days", "threshold": 1.0, "unit": "day"},
            "GATE-05": {"name": "nps_min_sample_size", "threshold": 10, "unit": "count"},
            "GATE-06": {"name": "renewal_dual_gate", "health_min": 70.0, "risk_max": 40.0},
            "GATE-07": {"name": "pipeline_stall_max_days", "threshold": 30.0, "unit": "day"},
            "GATE-08": {"name": "pipeline_hhi_max", "threshold": 2500.0, "unit": "index"},
        },
        "redlines": [
            "严禁越界处理支付与退款（移交 R14）",
            "严禁私自违规承诺未授权免单与兜底赔偿",
            "严禁泄露内部敏感私有备注",
        ],
    }

    def __init__(self, spec_file: str = SPEC_PATH):
        self._init_static_ledger(spec_file)

    def load_spec(self) -> Dict[str, Any]:
        """动态加载并结构化解析 CSM_SPEC.md。"""
        return self._load_static_spec(self.spec_file, self.SPEC_DATA,
                                      self._fallback_spec)

    def _fallback_spec(self) -> Dict[str, Any]:
        return {
            "version": "v11.0-fallback",
            "north_star": {"GRR": 0.90, "NRR": 1.15, "AHS": 75.0, "NPS": 30.0},
            "health_weights": {"usage": 30.0, "quality": 25.0, "relationship": 25.0, "commercial": 20.0},
            "gates": {},
            "redlines": [],
        }

    def audit_client_metrics(self, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """依据 8 维门禁账本对实际客户成功度量指标进行审查。"""
        results = []
        passed = True

        gates = self.spec_data.get("gates", {})

        # G1: 首响
        if "first_response_min" in metrics:
            val = float(metrics["first_response_min"])
            limit = gates["GATE-01"]["threshold"]
            ok = val <= limit
            if not ok: passed = False
            results.append({"gate": "GATE-01", "name": "首响时长", "actual": val, "limit": limit, "pass": ok})

        # G3: 重开率
        if "reopen_rate" in metrics:
            val = float(metrics["reopen_rate"])
            limit = gates["GATE-03"]["threshold"]
            ok = val <= limit
            if not ok: passed = False
            results.append({"gate": "GATE-03", "name": "工单重开率", "actual": val, "limit": limit, "pass": ok})

        # G5: NPS 样本量
        if "nps_sample_size" in metrics:
            val = int(metrics["nps_sample_size"])
            limit = gates["GATE-05"]["threshold"]
            ok = val >= limit
            if not ok: passed = False
            results.append({"gate": "GATE-05", "name": "NPS样本量", "actual": val, "limit": limit, "pass": ok})

        # G6: 续约双门槛
        if "health_score" in metrics and "risk_score" in metrics:
            h_val = float(metrics["health_score"])
            r_val = float(metrics["risk_score"])
            g6 = gates["GATE-06"]
            ok = (h_val >= g6["health_min"]) and (r_val <= g6["risk_max"])
            if not ok: passed = False
            results.append({
                "gate": "GATE-06",
                "name": "续约双门槛",
                "actual": f"Health={h_val}, Risk={r_val}",
                "limit": f"Health>={g6['health_min']}, Risk<={g6['risk_max']}",
                "pass": ok,
            })

        return {
            "all_gates_passed": passed,
            "checked_count": len(results),
            "gate_audit_results": results,
        }
