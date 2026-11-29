# -*- coding: utf-8 -*-
"""L06 共享横向决策内核（ScenarioMatrixCore）。

收敛来源：17 个角色的 `engines/scenario_matrix.py`（合计约 2119 行、最高相似度
0.861）。它们共享同一组底层语义：三维情景（悲观/基准/乐观）的裂变、
维度组合与笛卡尔积、命名与排序、结果落盘。

设计约定（与 `shared.engines.telemetry_watchdog.TelemetryCore` /
`shared.engines.session_memory.SessionMemoryCore` 一致）：
  - 公共工具一律以 `_` 开头，不污染角色类对外暴露的 API；
  - 角色差异通过类属性表达（ROLE / DIMS / LEVELS / BASE_KEY / STORE_PATH 等），
    默认值为“悲观 → 基准 → 乐观”的三档口径；
  - 角色文件只保留原类名、原方法名、原构造签名与领域语义（评分公式、情景
    字段、Markdown 列定义不做泛化，避免改变行为）。
"""
from __future__ import annotations

import copy
import json
import os
from typing import Any, Dict, Iterable, List, Optional, Sequence


class ScenarioMatrixCore:
    """参数化情景矩阵内核：档次 / 维度组合 / 排序 / 看板 / 落盘。"""

    # ------------------------------------------------------------------ #
    # 角色参数（子类覆盖；等价于旧文件里的模块级常量）
    # ------------------------------------------------------------------ #
    ROLE: str = "shared"
    DIMS: Sequence[str] = ()                       # 参与组合的决策维度
    LEVELS: Sequence[str] = ("pessimistic", "base", "optimistic")
    BASE_KEY: str = "base"                         # 基准档在 LEVELS 中的键
    STORE_PATH: Optional[str] = None               # 结果默认落盘路径
    JSON_INDENT: int = 2

    # ------------------------------------------------------------------ #
    # 基准 / 乐观 / 悲观
    # ------------------------------------------------------------------ #
    def _levels(self) -> List[str]:
        return list(self.LEVELS)

    def _level_index(self, key: Optional[str] = None) -> int:
        key = self.BASE_KEY if key is None else key
        try:
            return list(self.LEVELS).index(key)
        except ValueError:
            return 0

    def _level_at(self, offset: int) -> Optional[str]:
        """以基准档为中心取档位：-1 悲观，0 基准，+1 乐观。"""
        levels = self._levels()
        idx = self._level_index() + int(offset)
        return levels[idx] if 0 <= idx < len(levels) else None

    def _base_level(self) -> str:
        return self.BASE_KEY

    # ------------------------------------------------------------------ #
    # 维度组合生成 / 情景笛卡尔积
    # ------------------------------------------------------------------ #
    @staticmethod
    def _cartesian(dims: Sequence[str], levels: Sequence[Any]) -> List[Dict[str, Any]]:
        """按维度 × 档位生成组合：每维各取一个档位，返回有序组合列表。"""
        rows: List[Dict[str, Any]] = [{}]
        for dim in dims:
            rows = [dict(row, **{dim: level}) for row in rows for level in levels]
        return rows

    def _dimension_grid(self,
                        dims: Optional[Sequence[str]] = None,
                        levels: Optional[Sequence[Any]] = None) -> List[Dict[str, Any]]:
        return self._cartesian(self.DIMS if dims is None else dims,
                               self.LEVELS if levels is None else levels)

    # ------------------------------------------------------------------ #
    # 情景规格展开（每次调用返回独立副本，保持旧实现“每次新建”的语义）
    # ------------------------------------------------------------------ #
    @staticmethod
    def _expand(specs: Iterable[Dict[str, Any]],
                deep: bool = True) -> List[Dict[str, Any]]:
        items = [dict(spec) for spec in specs]
        return copy.deepcopy(items) if deep else items

    # ------------------------------------------------------------------ #
    # 命名与排序
    # ------------------------------------------------------------------ #
    @staticmethod
    def _rank(items: Iterable[Dict[str, Any]], key: str,
              reverse: bool = True,
              tie_key: Optional[str] = None) -> List[Dict[str, Any]]:
        """按 key 排序；tie_key 用于等值时的次键（升序），对齐旧元组排序。"""
        rows = list(items)
        if tie_key:
            rows = sorted(rows, key=lambda row: row[tie_key])
        return sorted(rows, key=lambda row: row[key], reverse=reverse)

    def _rank_inplace(self, items: Iterable[Dict[str, Any]], key: str,
                      reverse: bool = True, tie_key: Optional[str] = None,
                      rank_field: str = "rank", start: int = 1
                      ) -> List[Dict[str, Any]]:
        ranked = self._rank(items, key, reverse=reverse, tie_key=tie_key)
        for idx, row in enumerate(ranked, start):
            row[rank_field] = idx
        return ranked

    @classmethod
    def _pick(cls, items: Iterable[Dict[str, Any]], key: str,
              reverse: bool = True) -> Optional[Dict[str, Any]]:
        rows = cls._rank(items, key, reverse=reverse)
        return rows[0] if rows else None

    @classmethod
    def _recommend(cls, items: Iterable[Dict[str, Any]], name_key: str,
                   score_key: str, reverse: bool = True,
                   fallback: str = "") -> str:
        best = cls._pick(items, score_key, reverse=reverse)
        return best[name_key] if best else fallback

    # ------------------------------------------------------------------ #
    # 安全数学（评分 / 归一 / 加权）
    # ------------------------------------------------------------------ #
    @staticmethod
    def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
        return round(max(low, min(high, float(value))), 2)

    @staticmethod
    def _normalize(values: Sequence[float], invert: bool = False,
                   empty_value: float = 1.0) -> List[float]:
        vals = [float(v) for v in values]
        if not vals:
            return []
        lo, hi = min(vals), max(vals)
        if hi - lo == 0:
            return [empty_value for _ in vals]
        if invert:
            return [1 - (v - lo) / (hi - lo) for v in vals]
        return [(v - lo) / (hi - lo) for v in vals]

    @staticmethod
    def _weighted_sum(scores: Dict[str, float],
                      weights: Dict[str, float]) -> float:
        return sum(float(scores.get(key, 0)) * weight
                   for key, weight in weights.items())

    # ------------------------------------------------------------------ #
    # Markdown 看板（角色只提供标题 / 表头 / 对齐 / 行单元格）
    # ------------------------------------------------------------------ #
    @staticmethod
    def _table_lines(title: Optional[str], headers: Sequence[str],
                     aligns: Sequence[str],
                     rows: Iterable[Sequence[str]],
                     trailing_blank: bool = False) -> List[str]:
        lines: List[str] = []
        if title:
            lines.extend([title, ""])
        lines.append("| " + " | ".join(headers) + " |")
        lines.append("| " + " | ".join(aligns) + " |")
        for cells in rows:
            lines.append("| " + " | ".join(str(cell) for cell in cells) + " |")
        if trailing_blank:
            lines.append("")
        return lines

    @classmethod
    def _render_table(cls, title: Optional[str], headers: Sequence[str],
                      aligns: Sequence[str],
                      rows: Iterable[Sequence[str]],
                      trailing_blank: bool = False) -> str:
        return "\n".join(cls._table_lines(title, headers, aligns, rows,
                                          trailing_blank=trailing_blank))

    # ------------------------------------------------------------------ #
    # 结果落盘
    # ------------------------------------------------------------------ #
    @staticmethod
    def _ensure_parent(path: str) -> None:
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)

    @classmethod
    def _write_json(cls, path: str, data: Any,
                    indent: Optional[int] = None) -> str:
        cls._ensure_parent(path)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False,
                      indent=cls.JSON_INDENT if indent is None else indent)
        return path

    @classmethod
    def _write_text(cls, path: str, text: str) -> str:
        cls._ensure_parent(path)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def _persist(self, data: Any, json_path: Optional[str] = None,
                 md_path: Optional[str] = None,
                 markdown: Optional[str] = None) -> Dict[str, Optional[str]]:
        if json_path:
            self._write_json(json_path, data)
        if md_path and markdown is not None:
            self._write_text(md_path, markdown)
        return {"json_path": json_path, "md_path": md_path}
