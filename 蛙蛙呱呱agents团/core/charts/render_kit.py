# -*- coding: utf-8 -*-
"""图表渲染公共小工具（SVG 骨架 / 网格 / 图例 / 中位数 / alpha 色）。

2026-12-15 从 `core/charts/chart_renderers_ext.py`（1936 行）抽出的公共层，
供按图族拆分的渲染模块共用（`chart_renderers_ext` / `renderers_geo`）。
"""
from __future__ import annotations

from typing import Dict, List

_CAT = [f"var(--cat-{i})" for i in range(1, 9)]

W = 980


def _svg(title: str, h: int) -> List[str]:
    return [f'<svg viewBox="0 0 {W} {h}" role="img" aria-label="{title}">']


def _grid(out: List[str], top: float, plot_h: float, l: float, r: float,
          vmax: float, vmin: float = 0.0, fmt: str = ",.0f") -> None:
    """弱横向网格 + 左侧刻度（4 等分）。"""
    for i in range(5):
        y = top + plot_h * i / 4
        out.append(f'<line x1="{l:.1f}" y1="{y:.1f}" x2="{r:.1f}" y2="{y:.1f}" stroke="var(--line)" stroke-width="1"/>')
        out.append(f'<text x="{l - 8:.1f}" y="{y + 4:.1f}" fill="var(--muted)" font-size="11.5" text-anchor="end">{(vmax - (vmax - vmin) * i / 4):{fmt}}</text>')


def _legend_row(out: List[str], entries: List[Dict[str, str]], top: float,
                r: float) -> None:
    """右上角横排图例。entries: [{name, color, opacity?}]"""
    lx = r - sum(len(e["name"]) * 11.5 + 42 for e in entries)
    for e in entries:
        op = e.get("opacity", "0.9")
        out.append(f'<rect x="{lx:.1f}" y="{top - 22:.1f}" width="12" height="12" rx="2" fill="{e["color"]}" opacity="{op}"/>')
        out.append(f'<text x="{lx + 16:.1f}" y="{top - 12:.1f}" fill="var(--muted)" font-size="11.5">{e["name"]}</text>')
        lx += len(e["name"]) * 11.5 + 42


def _median(vals: List[float]) -> float:
    s = sorted(vals)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def _hex(c: str, a: float) -> str:
    """var(--x) 无法带透明度时退化为指定近似色的 rgba。仅用于需要 alpha 的场合。"""
    base = {"accent": (49, 94, 155), "ctx": (41, 47, 54), "critical": (179, 58, 50),
            "watch": (138, 101, 0), "healthy": (25, 112, 75)}[c]
    return f"rgba({base[0]},{base[1]},{base[2]},{a})"
