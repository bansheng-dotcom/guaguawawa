# -*- coding: utf-8 -*-
"""R07 RICE 排序：R×I×C/E + confidence 敏感性。"""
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

NAME = "rice"
DESC = "RICE 排序：Reach×Impact×Confidence/Effort + 敏感性"

EXAMPLES = [
    "rice --input artifacts/items.json",
]
RETURNS = {
    "ok": "是否产出排序",
    "checks": "固定为空列表（输入门禁在 s04_priority）",
    "rice": "RICE 排序结果（Reach×Impact×Confidence/Effort + 敏感性）",
    "error": "缺 items 时的错误信息",
}
NOT_FOR = [
    "输入没有 items 数组 → 先整理候选清单再调用",
    "ICE / 机会分排序 → 用 s04_priority 的 ice/opportunity",
    "对外报告出具 → 归 R01",
]


def add_parser(sp) -> None:
    p = sp.add_parser(NAME, help=DESC)
    p.add_argument("--input", required=True, help="JSON，含 items[]")


def run(args) -> Dict[str, Any]:
    data = c.load_json(args.input)
    if isinstance(data, dict):
        items = data.get("items", [])
    elif isinstance(data, list):
        items = data
    else:
        items = []
    if not items:
        return {"ok": False, "checks": [], "error": "缺 items"}
    return {"ok": True, "checks": [], "rice": business.rice(items)}
