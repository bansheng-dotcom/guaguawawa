# -*- coding: utf-8 -*-
"""R05 匹配差分技能（研究扩展）：处理组−对照组 + CI + 置换 p。"""
from __future__ import annotations

import csv
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.methods import core  # noqa: E402

NAME = "matched"
DESC = "匹配差分：两组均值差 + 自助法 CI + 置换 p"

# manifest 依赖 ACTIONS（与其它技能一致）；单动作技能用动作名作键
ACTIONS = {NAME: DESC}

EXAMPLES = [
    "matched --treat artifacts/treat.csv --control artifacts/control.csv --col amount",
]
RETURNS = {
    "ok": "是否成功执行", "checks": "检查项（本技能恒为空）",
    "matched": "匹配差分结果（均值差 + 自助法 CI + 置换 p）",
    "treat": "处理组文件路径", "control": "对照组文件路径", "col": "数值列名",
}
NOT_FOR = [
    "多组比较或交互效应 → 交 r06 分析师的 anova / ttest",
    "两组差异的业务归因与结论 → 交 r06 分析师，本角色只呈证据",
    "替客户判断该不该采用该处理方案 → 本角色只呈区间与 p 值，拍板归 r01 主理人",
]


def add_parser(sp) -> None:
    p = sp.add_parser(NAME, help=DESC)
    p.add_argument("--treat", required=True)
    p.add_argument("--control", required=True)
    p.add_argument("--col", required=True)
    p.set_defaults(action=NAME)


def _col(path: str, name: str) -> List[float]:
    with open(path, encoding="utf-8-sig") as fh:
        return [float(r[name]) for r in csv.DictReader(fh) if r.get(name) not in (None, "")]


def run(args) -> Dict[str, Any]:
    out = core.matched_diff(_col(args.treat, args.col), _col(args.control, args.col))
    return {"ok": True, "checks": [], "matched": out,
            "treat": args.treat, "control": args.control, "col": args.col}
