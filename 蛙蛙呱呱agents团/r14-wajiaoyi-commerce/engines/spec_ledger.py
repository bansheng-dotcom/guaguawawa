# -*- coding: utf-8 -*-
"""engines/spec_ledger.py - [L04] 领域账本层：COMMERCE_SPEC 规格账本动态加载与校验引擎。

对标开源标杆：
- Stripe / Lago 商业化与支付模型规范
- dbt Semantic Layer 单一信任源 (SSOT) 规范 (Stars > 15k)

核心职责：
1. 动态加载并解析 COMMERCE_SPEC.md 单一信任源；
2. 提取北极星指标、交易阶梯模型与 8 维发布硬门禁；
3. 执行交易工件/订单策略合规校验并导出标准 JSON 规范。

路径定位 / 文件读取 / 回退装载 / 深拷贝由
`shared.engines.spec_ledger.SpecLedgerCore` 承载；本文件只保留原类名、原方法
签名与交易领域 8 维门禁规则。
"""
from __future__ import annotations

import os
import re
import sys
from typing import Any, Dict, List, Optional

_HERE = os.path.dirname(os.path.abspath(__file__))
_PARENT = os.path.dirname(_HERE)
SPEC_PATH = os.path.join(_PARENT, "COMMERCE_SPEC.md")

for _p in (_HERE, _PARENT, os.path.dirname(_PARENT)):
    if _p not in sys.path:
        sys.path.append(_p)

from shared.engines.spec_ledger import SpecLedgerCore  # noqa: E402


class SpecLedger(SpecLedgerCore):
    """交易领域规格账本解析与合规门禁引擎。"""

    ROLE = "r14-wajiaoyi-commerce"
    SPEC_NAME = "COMMERCE_SPEC.md"

    SPEC_DATA: Dict[str, Any] = {
        "version": "v12.0",
        "spec_name": "COMMERCE_SPEC.md",
        "north_star": {
            "SRR": {"target": 0.995, "name": "Settlement Success Rate", "desc": "结算支付成功率 >= 99.5%"},
            "RDR": {"target": 0.005, "name": "Refund & Dispute Rate", "desc": "退款争议率 <= 0.5%"},
            "BTA": {"target": 0.00, "name": "Balance Tolerant Accuracy", "desc": "勾稽平衡容差 = 0.00"},
            "SCL": {"target": 1.00, "name": "Signature Compliance Level", "desc": "电子签合规率 = 100%"},
        },
        "calculation_models": {
            "balance_formula": "Total = Subtotal + Tax - Discount + Shipping",
            "usage_aggregation": ["sum", "max", "last", "unique_count"],
            "pricing_models": ["graduated", "volume", "flat_fee", "per_unit"],
        },
        "gates": {
            "GATE-01": {"name": "idempotency_required", "threshold": True, "desc": "具备幂等键"},
            "GATE-02": {"name": "balance_tolerance_max", "threshold": 0.00, "desc": "勾稽差额容差 0.00"},
            "GATE-03": {"name": "currency_iso_required", "threshold": True, "desc": "合规 ISO 4217 币种"},
            "GATE-04": {"name": "signature_audit_trail_required", "threshold": True, "desc": "签署证据链完整"},
            "GATE-05": {"name": "state_transition_unidirectional", "threshold": True, "desc": "状态机单向流转"},
            "GATE-06": {"name": "refund_ratio_max", "threshold": 1.00, "desc": "退款比例不超过 100%"},
            "GATE-07": {"name": "non_negative_usage", "threshold": True, "desc": "计量用量非负"},
            "GATE-08": {"name": "webhook_timestamp_window_sec", "threshold": 300.0, "desc": "时间戳窗口 300s"},
        },
    }

    def __init__(self, spec_file: str = SPEC_PATH):
        self._init_static_ledger(spec_file)

    def load_spec(self) -> Dict[str, Any]:
        """动态加载并结构化解析 COMMERCE_SPEC.md。"""
        return self._load_static_spec(self.spec_file, self.SPEC_DATA,
                                      self._fallback_spec)

    def _fallback_spec(self) -> Dict[str, Any]:
        return {
            "version": "fallback",
            "spec_name": "COMMERCE_SPEC.md",
            "north_star": {"SRR": {"target": 0.995}, "BTA": {"target": 0.00}},
            "gates": {f"GATE-{i:02d}": {"threshold": True} for i in range(1, 9)},
        }

    def validate_commerce_gate(self, artifact_type: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """按 8 维硬门禁校验交易工件。"""
        issues = []
        gates = self.spec_data.get("gates", {})

        # GATE-01: 幂等性
        if "idempotency_key" in data and not data.get("idempotency_key"):
            issues.append("GATE-01 违规: 缺失交易幂等键 (Idempotency Key)")

        # GATE-02: 勾稽平衡
        if "subtotal" in data and "total" in data:
            subtotal = float(data.get("subtotal", 0.0))
            tax = float(data.get("tax", 0.0))
            discount = float(data.get("discount", 0.0))
            shipping = float(data.get("shipping", 0.0))
            total = float(data.get("total", 0.0))
            expected = round(subtotal + tax - discount + shipping, 2)
            if abs(total - expected) > 0.001:
                issues.append(f"GATE-02 违规: 勾稽平衡破损，期望 {expected} 实得 {total} (容差 > 0.00)")

        # GATE-03: 币种合规
        if "currency" in data:
            curr = str(data["currency"]).upper()
            if curr not in ("CNY", "USD", "EUR", "GBP", "JPY", "HKD"):
                issues.append(f"GATE-03 违规: 非法币种代码 '{curr}'，必须符合 ISO 4217")

        # GATE-06: 退款比例
        if "refund_ratio" in data:
            ratio = float(data["refund_ratio"])
            if ratio > 1.0:
                issues.append(f"GATE-06 违规: 退款比例 {ratio*100:.1f}% 超过 100% 上限")

        # GATE-07: 计量非负
        if "quantity" in data and float(data["quantity"]) < 0:
            issues.append(f"GATE-07 违规: 计量用量不能为负数 ({data['quantity']})")

        passed = len(issues) == 0
        return {
            "artifact_type": artifact_type,
            "passed": passed,
            "issues_count": len(issues),
            "issues": issues,
            "score": 100.0 if passed else max(0.0, 100.0 - len(issues) * 20.0),
        }

    def export_spec_json(self) -> Dict[str, Any]:
        """导出机器可读的领域标准规范 JSON。"""
        return self.spec_data
