# -*- coding: utf-8 -*-
"""空间 / 关系图族（viz-39…42）：填色格网地图 / 符号地图 / 地理流向 / 网络图。

2026-12-15 从 `core/charts/chart_renderers_ext.py`（1936 行）按图族拆出。
渲染纪律逐条保留（来源 references/chart_prompts_48.json）：
  choropleth 0 与缺失不同色；未匹配项如实列出；离线格网
  symbol_map 符号大小按面积映射 + 尺寸图例
  geo_flow   线宽∝流量；主通道数值标注
  network    节点大小/边宽各只表达一个指标；等比绘图区
"""
from __future__ import annotations

import math
from typing import Any, Dict

from .render_kit import W, _svg

#: 省级行政区示意格网坐标（列,行）——离线格网地图（非精确地理边界）
_PROVINCE_GRID: Dict[str, tuple] = {
    "新疆": (0, 0), "内蒙古": (4, 0), "黑龙江": (7, 0),
    "甘肃": (1, 1), "宁夏": (3, 1), "陕西": (4, 1), "山西": (5, 1), "北京": (6, 1), "吉林": (7, 1),
    "青海": (1, 2), "四川": (2, 2), "重庆": (3, 2), "河南": (4, 2), "山东": (5, 2), "河北": (6, 2), "辽宁": (7, 2),
    "西藏": (0, 3), "云南": (2, 3), "贵州": (3, 3), "湖北": (4, 3), "江苏": (5, 3), "天津": (6, 3), "上海": (7, 3),
    "广西": (3, 4), "湖南": (4, 4), "安徽": (5, 4), "浙江": (6, 4),
    "江西": (4, 5), "福建": (5, 5), "台湾": (6, 5),
    "广东": (4, 6), "香港": (5, 6), "澳门": (6, 6),
    "海南": (3, 6),
}


def choropleth_chart(chart: Dict[str, Any]) -> str:
    regions = chart["regions"]          # [{name, value}]（value 可为 None=缺失）
    by_name = {r["name"]: r["value"] for r in regions}
    matched = {k: v for k, v in by_name.items() if k in _PROVINCE_GRID}
    unmatched = [k for k in by_name if k not in _PROVINCE_GRID]
    vals = [v for v in matched.values() if v is not None and v != 0]
    vmax = max(vals) if vals else 1.0
    cell, gap = 84, 8
    L, T = 210, 84
    rows_n, cols_n = 7, 8
    H = T + rows_n * (cell + gap) + 110
    out = _svg(chart["title"], H)
    out.append(f'<text x="{L}" y="{T - 48}" fill="var(--muted)" font-size="11.5">离线示意格网（非精确地理边界）· 单位：{chart.get("unit", "")} · 等距分级（0/低/中/高）</text>')
    rate = len(matched) / len(by_name) * 100 if by_name else 100
    out.append(f'<text x="{L}" y="{T - 30}" fill="var(--muted)" font-size="11.5">地区匹配率 {rate:.0f}%（{len(matched)}/{len(by_name)}）</text>')
    drawn = set()
    for name, (c, r_) in _PROVINCE_GRID.items():
        x = L + c * (cell + gap)
        y = T + r_ * (cell + gap)
        if name in matched:
            v = matched[name]
            drawn.add(name)
            if v is None:
                out.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="4" fill="var(--surface-strong)" stroke="var(--line)"/>')
                out.append(f'<line x1="{x + 8}" y1="{y + cell - 8}" x2="{x + cell - 8}" y2="{y + 8}" stroke="var(--line-strong)" stroke-width="1.4"/>')
                out.append(f'<text x="{x + cell/2}" y="{y + cell/2 - 4}" fill="var(--muted)" font-size="11" text-anchor="middle">缺失</text>')
            elif v == 0:
                out.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="4" fill="var(--surface-strong)" stroke="var(--line-strong)"/>')
                out.append(f'<text x="{x + cell/2}" y="{y + cell/2 + 4}" fill="var(--muted)" font-size="11.5" text-anchor="middle">{name}</text>')
                out.append(f'<text x="{x + cell/2}" y="{y + cell/2 + 20}" fill="var(--muted)" font-size="10.5" text-anchor="middle">0</text>')
            else:
                t = v / vmax
                out.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="4" fill="var(--theme-accent)" opacity="{0.12 + t * 0.78:.2f}"/>')
                tc = "var(--paper)" if t > 0.55 else "var(--ink)"
                out.append(f'<text x="{x + cell/2}" y="{y + cell/2 - 2}" fill="{tc}" font-size="12" font-weight="700" text-anchor="middle">{name}</text>')
                out.append(f'<text x="{x + cell/2}" y="{y + cell/2 + 18}" fill="{tc}" font-size="11.5" text-anchor="middle">{v:,.0f}</text>')
        else:
            out.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="4" fill="none" stroke="var(--line)" stroke-dasharray="4 3"/>')
            out.append(f'<text x="{x + cell/2}" y="{y + cell/2 + 4}" fill="var(--line-strong)" font-size="11" text-anchor="middle">{name}</text>')
    # 图例
    ly = T + rows_n * (cell + gap) + 24
    for k, (op, lab) in enumerate([(0.9, f"高 {vmax:,.0f}"), (0.5, "中"), (0.12, f"低 >0"), (0.0, "0")]):
        if op > 0:
            out.append(f'<rect x="{L + k * 120:.0f}" y="{ly:.0f}" width="16" height="12" fill="var(--theme-accent)" opacity="{op}"/>')
        else:
            out.append(f'<rect x="{L + k * 120:.0f}" y="{ly:.0f}" width="16" height="12" fill="var(--surface-strong)" stroke="var(--line-strong)"/>')
        out.append(f'<text x="{L + k * 120 + 22:.0f}" y="{ly + 10:.0f}" fill="var(--muted)" font-size="11.5">{lab}</text>')
    out.append(f'<rect x="{L + 480:.0f}" y="{ly:.0f}" width="16" height="12" fill="var(--surface-strong)" stroke="var(--line)"/>')
    out.append(f'<line x1="{L + 483:.0f}" y1="{ly + 10:.0f}" x2="{L + 493:.0f}" y2="{ly + 2:.0f}" stroke="var(--line-strong)" stroke-width="1.2"/>')
    out.append(f'<text x="{L + 502:.0f}" y="{ly + 10:.0f}" fill="var(--muted)" font-size="11.5">缺失（≠0）</text>')
    if unmatched:
        out.append(f'<text x="{L}" y="{ly + 34}" fill="var(--watch)" font-size="11.5">未匹配（无格网坐标，未绘制）：{"、".join(unmatched)}</text>')
    out.append("</svg>")
    return "\n          ".join(out)


def symbol_map_chart(chart: Dict[str, Any]) -> str:
    pts = chart["points"]               # [{name, lon, lat, value, accent?}]
    H, TOP, BOT, L, R = 480, 60, 64, 80, W - 240
    plot_w, plot_h = R - L, H - TOP - BOT
    lons = [p["lon"] for p in pts]; lats = [p["lat"] for p in pts]
    lon0, lon1 = min(lons), max(lons)
    lat0, lat1 = min(lats), max(lats)
    # 等距圆柱近似：经度线性；纬度按 cos(mid) 校正纵横比
    mid_lat = math.radians((lat0 + lat1) / 2)
    aspect = abs(lon1 - lon0) * math.cos(mid_lat) / max(abs(lat1 - lat0), 1e-6)
    if aspect > plot_w / plot_h:
        pw = plot_w; ph = pw / aspect
    else:
        ph = plot_h; pw = ph * aspect
    px0 = L + (plot_w - pw) / 2
    py0 = TOP + (plot_h - ph) / 2
    def X(lon): return px0 + pw * (lon - lon0) / ((lon1 - lon0) or 1)
    def Y(lat): return py0 + ph * (1 - (lat - lat0) / ((lat1 - lat0) or 1))
    vmax = max(p["value"] for p in pts) or 1.0
    RMAX = 26
    def R_(v): return math.sqrt(v / vmax) * RMAX     # 面积映射
    out = _svg(chart["title"], H)
    out.append(f'<rect x="{px0:.1f}" y="{py0:.1f}" width="{pw:.1f}" height="{ph:.1f}" fill="var(--surface)" stroke="var(--line-strong)"/>')
    out.append(f'<text x="{L}" y="{TOP - 16}" fill="var(--muted)" font-size="11.5">等距圆柱近似投影（非精确地图）· 单位：{chart.get("unit", "")}</text>')
    for p in sorted(pts, key=lambda q: -q["value"]):
        col = "var(--theme-accent)" if p.get("accent") else "var(--series-context)"
        out.append(f'<circle cx="{X(p["lon"]):.1f}" cy="{Y(p["lat"]):.1f}" r="{R_(p["value"]):.1f}" fill="{col}" opacity="{"0.75" if p.get("accent") else "0.45"}" stroke="{"var(--theme-accent)" if p.get("accent") else "var(--line-strong)"}" stroke-width="1.2"/>')
        out.append(f'<text x="{X(p["lon"]):.1f}" y="{Y(p["lat"]) - R_(p["value"]) - 6:.1f}" fill="var(--ink)" font-size="11.5" font-weight="700" text-anchor="middle">{p["name"]} {p["value"]:,.0f}</text>')
    # 尺寸图例
    lx = R + 40
    out.append(f'<text x="{lx}" y="{TOP + 8}" fill="var(--muted)" font-size="11.5">符号大小（面积映射 √）</text>')
    for k, frac in enumerate([1.0, 0.5, 0.25]):
        cy_ = TOP + 44 + k * 70
        out.append(f'<circle cx="{lx + RMAX + 4:.0f}" cy="{cy_:.0f}" r="{R_(vmax * frac):.1f}" fill="var(--series-context)" opacity="0.3" stroke="var(--line-strong)"/>')
        out.append(f'<text x="{lx + 2 * RMAX + 16:.0f}" y="{cy_ + 4:.0f}" fill="var(--muted)" font-size="11.5">{vmax * frac:,.0f}</text>')
    out.append("</svg>")
    return "\n          ".join(out)


def geo_flow_chart(chart: Dict[str, Any]) -> str:
    pts = {p["id"]: p for p in chart["points"]}    # [{id, name, lon, lat}]
    flows = chart["flows"]              # [{from, to, value}]
    for f in flows:
        if f["from"] not in pts or f["to"] not in pts:
            raise ValueError(f"geo_flow: 流向引用未注册点位 {f['from']!r}/{f['to']!r}")
    H, TOP, BOT, L, R = 480, 60, 56, 80, W - 60
    plot_w, plot_h = R - L, H - TOP - BOT
    lons = [p["lon"] for p in pts.values()]; lats = [p["lat"] for p in pts.values()]
    lon0, lon1, lat0, lat1 = min(lons), max(lons), min(lats), max(lats)
    mid_lat = math.radians((lat0 + lat1) / 2)
    aspect = abs(lon1 - lon0) * math.cos(mid_lat) / max(abs(lat1 - lat0), 1e-6)
    if aspect > plot_w / plot_h:
        pw = plot_w; ph = pw / aspect
    else:
        ph = plot_h; pw = ph * aspect
    px0 = L + (plot_w - pw) / 2
    py0 = TOP + (plot_h - ph) / 2
    def X(lon): return px0 + pw * (lon - lon0) / ((lon1 - lon0) or 1)
    def Y(lat): return py0 + ph * (1 - (lat - lat0) / ((lat1 - lat0) or 1))
    vmax = max(f["value"] for f in flows) or 1.0
    WMAX = 14
    main = max(flows, key=lambda q: (q["value"], q["from"], q["to"])) if flows else None
    out = _svg(chart["title"], H)
    out.append(f'<rect x="{px0:.1f}" y="{py0:.1f}" width="{pw:.1f}" height="{ph:.1f}" fill="var(--surface)" stroke="var(--line-strong)"/>')
    out.append(f'<text x="{L}" y="{TOP - 16}" fill="var(--muted)" font-size="11.5">等距圆柱近似投影 · 线宽∝流量 · 弧线方向 起点终点</text>')
    for f in flows:
        a, b = pts[f["from"]], pts[f["to"]]
        x0, y0 = X(a["lon"]), Y(a["lat"])
        x1, y1 = X(b["lon"]), Y(b["lat"])
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2 - max(abs(x1 - x0), abs(y1 - y0)) * 0.22
        lw = max(1.6, WMAX * f["value"] / vmax)
        is_main = main is not None and f is main
        out.append(f'<path d="M {x0:.1f} {y0:.1f} Q {mx:.1f} {my:.1f} {x1:.1f} {y1:.1f}" fill="none" stroke="var(--theme-accent)" stroke-width="{lw:.1f}" opacity="{"0.6" if is_main else "0.25"}"/>')
        out.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="{lw * 0.8 + 2:.1f}" fill="var(--theme-accent)" opacity="0.9"/>')
        if is_main:
            out.append(f'<text x="{mx:.1f}" y="{my - 8:.1f}" fill="var(--theme-accent)" font-size="12" font-weight="700" text-anchor="middle">主通道 {a["name"]}→{b["name"]} {f["value"]:,.0f}</text>')
    for p in pts.values():
        x, y = X(p["lon"]), Y(p["lat"])
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5.5" fill="var(--ink)"/>')
        out.append(f'<text x="{x:.1f}" y="{y - 10:.1f}" fill="var(--ink)" font-size="11.5" font-weight="700" text-anchor="middle">{p["name"]}</text>')
    out.append("</svg>")
    return "\n          ".join(out)


def network_chart(chart: Dict[str, Any]) -> str:
    nodes = chart["nodes"]              # [{id, label, size?}]
    edges = chart["edges"]              # [{a, b, weight?}]
    node_ids = {n["id"] for n in nodes}
    for e in edges:
        if e["a"] not in node_ids or e["b"] not in node_ids:
            raise ValueError(f"network: 边引用未注册节点 {e['a']!r}/{e['b']!r}")
    if len(nodes) > 30:
        raise ValueError("network: 节点超过 30（viz-42 纪律），先筛选或聚合")
    size_field = chart.get("node_size_label", "度数")
    # 等比绘图区（正方形区域，viz-42 纪律）
    side = 620
    cx, cy = W * 0.44, 348
    r = side * 0.36
    n = len(nodes)
    ordered = sorted(nodes, key=lambda x: x["id"])
    pos = {}
    for i, nd in enumerate(ordered):
        a = math.radians(-90 + 360 * i / n)
        pos[nd["id"]] = (cx + r * math.cos(a), cy + r * math.sin(a), a)
    deg = {nd["id"]: 0 for nd in nodes}
    for e in edges:
        deg[e["a"]] += 1
        deg[e["b"]] += 1
    smax = max((nd.get("size") or deg[nd["id"]] for nd in nodes), default=1) or 1
    wmax = max((e.get("weight", 1) for e in edges), default=1) or 1
    H = 700
    out = _svg(chart["title"], H)
    out.append(f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="{r:.0f}" fill="none" stroke="var(--line)" stroke-width="1"/>')
    for e in edges:
        x0, y0, _ = pos[e["a"]]
        x1, y1, _ = pos[e["b"]]
        lw = 1 + 7 * e.get("weight", 1) / wmax
        out.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="var(--series-context)" stroke-width="{lw:.1f}" opacity="0.3"/>')
    for nd in ordered:
        x, y, a = pos[nd["id"]]
        s = nd.get("size") or deg[nd["id"]]
        rr = 6 + 20 * math.sqrt(s / smax)      # 面积映射
        accent = nd.get("accent")
        col = "var(--theme-accent)" if accent else "var(--series-context)"
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rr:.1f}" fill="{col}" opacity="{"0.9" if accent else "0.65"}" stroke="var(--paper)" stroke-width="1.5"/>')
        lx = cx + (r + 46) * math.cos(a)
        ly = cy + (r + 46) * math.sin(a)
        anchor = "start" if math.cos(a) > 0.15 else ("end" if math.cos(a) < -0.15 else "middle")
        out.append(f'<text x="{lx:.1f}" y="{ly + 4:.1f}" fill="var(--ink)" font-size="12" font-weight="700" text-anchor="{anchor}">{nd["label"]}</text>')
    # 图例与绘图区分离（右下角）
    out.append(f'<text x="{W - 250}" y="{H - 96}" fill="var(--muted)" font-size="11.5">● 大小 = {size_field}（面积映射）</text>')
    out.append(f'<text x="{W - 250}" y="{H - 74}" fill="var(--muted)" font-size="11.5">— 边宽 = {chart.get("edge_width_label", "联系强度")}（各自只表达一个指标）</text>')
    out.append(f'<text x="{W - 250}" y="{H - 52}" fill="var(--muted)" font-size="11.5">布局：环形等比（无地理含义）</text>')
    out.append("</svg>")
    return "\n          ".join(out)
