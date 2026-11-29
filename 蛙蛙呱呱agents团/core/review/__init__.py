# -*- coding: utf-8 -*-
"""core/review —— 独立验收层（P2）。

R04（蛙挑刺）与 R03（蛙守线）在收卡后各跑一次，产出可签字的 signoff：
    r04_signoff.json   证据/结构/证伪/边界复核
    r03_signoff.json   合规红线复核

边界：这两个模块是**确定性复核**，不是 LLM 角色扮演。
它们拦的是「字段缺、来源缺、只有 D 级源、没写证伪、命中红线词」，
不替代人工评审；但足以让「假报告」在 collect 阶段就停下。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from .r03_compliance import review as review_r03
from .r04_reviewer import review as review_r04


def run_reviews(project: str | Path, claims: Dict[str, Any]) -> Dict[str, Any]:
    r03 = review_r03(claims)
    r04 = review_r04(claims)
    out = Path(project)
    try:
        import json
        out.mkdir(parents=True, exist_ok=True)
        (out / "r04_signoff.json").write_text(
            json.dumps(r04, ensure_ascii=False, indent=2), encoding="utf-8")
        (out / "r03_signoff.json").write_text(
            json.dumps(r03, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:  # noqa: BLE001  落盘失败不阻断返回值
        pass
    return {"r04": r04, "r03": r03}


__all__ = ["run_reviews", "review_r03", "review_r04"]
