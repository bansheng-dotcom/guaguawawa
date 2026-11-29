# -*- coding: utf-8 -*-
"""R18 数据画像：缺失/基数/重复/PSI。"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict

from . import _common as c

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.methods import business  # noqa: E402

DEPTH = "L3"

NAME = "profile"
DESC = "数据画像：缺失率/基数/重复 + 时间切分 PSI"

EXAMPLES = [
    "profile --input artifacts/orders.csv --columns amount,channel --time order_date",
]
RETURNS = {
    "ok": "画像是否可用",
    "checks": "预留检查项（当前为空）",
    "profile": {
        "rows": "行数", "duplicate_rows": "完全重复行数",
        "columns": "{列名: {missing_pct, distinct, psi?}}",
        "note": "PSI 判读提示",
    },
}
NOT_FOR = [
    "判定数据能否进分析环境 → 用 quality check",
    "做显著性检验或因果归因 → 交 R06 的统计技能",
    "校验表字段类型与 owner → 用 catalog entry",
]


def add_parser(sp) -> None:
    p = sp.add_parser(NAME, help=DESC)
    p.add_argument("--input", required=True)
    p.add_argument("--columns", required=True, help="逗号分隔列")
    p.add_argument("--time", default=None, help="时间列；用于 PSI")


def run(args) -> Dict[str, Any]:
    rows = c.load_csv(args.input)
    if not rows:
        return {"ok": False, "checks": [], "error": "空数据"}
    cols = [x.strip() for x in args.columns.split(",") if x.strip()]
    return {"ok": True, "checks": [],
            "profile": business.data_profile(rows, cols, args.time)}
