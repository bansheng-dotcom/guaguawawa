# -*- coding: utf-8 -*-
"""R03 伴生资产交付与机器可消费规格包 (L07 伴生消费层)。

对标高星标杆: Onlook / Design-to-Code (AST 转换)
在输出人类可读的深度分析报告 (Markdown/HTML) 时，同时伴生导出标准化的机器 JSON 资产，
供前端图表引擎 (Vega/ECharts) 或下游业务系统 (ERP/CRM) 无缝调用。

实现已收敛到 `shared.engines.asset_bundle.AssetBundleCore`，本文件只保留角色 API。
"""
from __future__ import annotations

import os
from typing import Any, Dict

from shared.engines.asset_bundle import AssetBundleCore


class FinancialAssetBundle(AssetBundleCore):
    """财务合规伴生资产交付包生成器。"""

    ROLE = "r03"
    BUNDLE_DIR_NAME = "bundles"

    @classmethod
    def bundle(cls, out_dir: str, spec_name: str, data: Dict[str, Any]) -> Dict[str, str]:
        """将数据资产导出为 JSON 规格包及其他辅助格式。"""
        cls._ensure_dir(out_dir)

        # 1. 导出主规格文件 (Financial AST)
        ast_path = os.path.join(out_dir, f"{spec_name}.json")
        cls._dump_json(ast_path, data)

        # 2. 导出标准的 Vega-Lite 配置 (图表描述符)
        vega_path = os.path.join(out_dir, f"{spec_name}_chart.json")
        vega_spec = {
            "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
            "description": "CFO 财务自动图表",
            "data": {"values": data.get("chart_data", [])},
            "mark": "bar",
            "encoding": {
                "x": {"field": "label", "type": "nominal"},
                "y": {"field": "value", "type": "quantitative"}
            }
        }
        cls._dump_json(vega_path, vega_spec)

        return {"ast": ast_path, "vega": vega_path}
