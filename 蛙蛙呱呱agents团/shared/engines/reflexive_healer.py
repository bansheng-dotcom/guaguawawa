# -*- coding: utf-8 -*-
"""L03 共享自愈反思内核（ReflexiveHealerCore）。

收敛来源：14 个角色的 `engines/reflexive_healer.py`（合计 2764 行，最高同名
相似度 0.882）。公共语义收敛到本文件：

* 故障探测：关键词红线表 / 正则红线表扫描，命中即按角色模板抛出；
* 诊断：统一 findings 契约（code / severity / message / path / handoff）；
* 自愈动作：别名归一、份额归一、缺省字段补齐（由角色 heal 方法组合）；
* 重试 / 回退：有界反思闭环（探测→自愈→复检，最多 MAX_ATTEMPTS 轮）；
* 结果记录与落盘：快照 / 摘要 / 去重笔记 / JSON 工件落盘。

角色差异用类属性表达（ROLE / LAYER / MAX_ATTEMPTS / HEAL_ACTIONS /
STORE_PATH），默认值与原实现一致。公共方法一律以下划线开头，避免污染角色类
对外 API；角色文件只保留原类名、原方法名、原构造签名与领域自愈动作。
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Callable, Dict, Iterator, List, Optional, Sequence, Tuple


class ReflexiveHealerCore:
    """参数化自愈反思内核：探测 → 诊断 → 自愈 → 重试/回退 → 记录落盘。"""

    # ------------------------------------------------------------------ #
    # 角色参数（子类覆盖；等价于旧文件里的模块级常量与策略）
    # ------------------------------------------------------------------ #
    ROLE: str = "shared"
    LAYER: str = "L03"
    MAX_ATTEMPTS: int = 3
    HEAL_ACTIONS: Dict[str, Any] = {}
    STORE_PATH: Optional[str] = None

    # ------------------------------------------------------------------ #
    # 故障探测：关键词红线
    # ------------------------------------------------------------------ #
    @staticmethod
    def _find_keyword(text: Any, keywords: Sequence[Any],
                      case_sensitive: bool = True) -> Optional[Any]:
        """返回命中的第一个关键词；未命中返回 None（保留原关键词原值）。"""
        haystack = text if case_sensitive else text.lower()
        for keyword in keywords or ():
            if keyword in haystack:
                return keyword
        return None

    @staticmethod
    def _find_keywords(text: Any, keywords: Sequence[Any],
                       case_sensitive: bool = True) -> List[Any]:
        """返回命中的全部关键词（保持表内顺序，允许同一文本多处命中）。"""
        haystack = text if case_sensitive else text.lower()
        return [keyword for keyword in keywords or () if keyword in haystack]

    @classmethod
    def _find_keyword_rule(cls, text: Any, rules: Sequence[Any],
                           case_sensitive: bool = True,
                           keyword_key: str = "keywords"
                           ) -> Optional[Tuple[Any, Any]]:
        """在规则表里按顺序找第一个命中项，返回 (rule, keyword)。"""
        for rule in rules or ():
            keywords = rule if isinstance(rule, (list, tuple, set)) \
                else (rule.get(keyword_key) or ())
            hit = cls._find_keyword(text, keywords, case_sensitive=case_sensitive)
            if hit is not None:
                return rule, hit
        return None

    # ------------------------------------------------------------------ #
    # 诊断：findings 契约
    # ------------------------------------------------------------------ #
    @staticmethod
    def _finding(code: str, severity: str, message: str,
                 path: str, handoff: str = "") -> Dict[str, Any]:
        return {"code": code, "severity": severity, "message": message,
                "path": path, "handoff": handoff}

    # ------------------------------------------------------------------ #
    # 深遍历（dot / JSON Pointer 两种路径风格）
    # ------------------------------------------------------------------ #
    @staticmethod
    def _child(path: str, key: Any) -> str:
        return f"{path}.{key}" if path else str(key)

    @classmethod
    def _walk(cls, node: Any, path: str = "", *, style: str = "dot",
              skip_private: bool = False, include_root: bool = True,
              sequence_types: Tuple[type, ...] = (list,)) -> Iterator[Tuple[str, Any]]:
        """深度优先遍历 dict / 序列容器，产出 (path, value)。"""
        if include_root:
            yield path, node
        if isinstance(node, dict):
            for key, value in node.items():
                if skip_private and str(key).startswith("_"):
                    continue
                child = f"{path}/{key}" if style == "pointer" else cls._child(path, key)
                yield from cls._walk(value, child, style=style,
                                     skip_private=skip_private,
                                     sequence_types=sequence_types)
        elif isinstance(node, sequence_types) and not isinstance(node, (str, bytes, dict)):
            for index, value in enumerate(node):
                child = f"{path}/{index}" if style == "pointer" else f"{path}[{index}]"
                yield from cls._walk(value, child, style=style,
                                     skip_private=skip_private,
                                     sequence_types=sequence_types)

    # ------------------------------------------------------------------ #
    # 自愈动作：别名归一 / 份额归一 / 笔记去重
    # ------------------------------------------------------------------ #
    @classmethod
    def _remap_aliases(cls, record: Dict[str, Any], alias_map: Dict[str, str],
                       message: str = "Mapped alias '{alias}' -> '{std}'"
                       ) -> Tuple[Dict[str, Any], List[str]]:
        """把别名键原位改名为标准键（仅当标准键不存在），返回 (新记录, 动作)。"""
        healed = dict(record)
        actions: List[str] = []
        for alias, standard in alias_map.items():
            if alias in healed and standard not in healed:
                healed[standard] = healed.pop(alias)
                actions.append(message.format(alias=alias, std=standard))
        return healed, actions

    @staticmethod
    def _numbers(shares: Sequence[Any]) -> Optional[List[float]]:
        """份额列表转浮点；含 bool / 非数值返回 None（不误判）。"""
        numbers: List[float] = []
        for value in shares:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return None
            numbers.append(float(value))
        return numbers

    @classmethod
    def _normalize_shares(cls, shares: Sequence[Any], target: float = 100.0,
                          tolerance: float = 0.01,
                          decimals: int = 2) -> Optional[List[float]]:
        """按比例归一到 target 并调平末位余数；已归一或非数值返回 None。"""
        numbers = cls._numbers(shares)
        if not numbers:
            return None
        total = sum(numbers)
        if total <= 0:
            return None
        if abs(total - target) <= tolerance:
            return None
        scaled = [round(number * target / total, decimals) for number in numbers]
        remainder = round(target - sum(scaled), decimals)
        scaled[-1] = round(scaled[-1] + remainder, decimals)
        return scaled

    @staticmethod
    def _dedupe(items: Sequence[Any]) -> List[Any]:
        return list(dict.fromkeys(items))

    # ------------------------------------------------------------------ #
    # 重试 / 回退：有界反思闭环
    # ------------------------------------------------------------------ #
    def _bounded_reflect(self, artifact: Any, *, audit: Callable[[Any], List[Any]],
                         heal: Callable[[Any, List[Any], int], Any],
                         max_rounds: Optional[int] = None,
                         snapshot: Optional[Callable[[Any], Any]] = None
                         ) -> Tuple[Any, int, bool, List[Any]]:
        """探测→自愈→复检；不收敛或达到轮次上限即停（不静默吞掉残差）。

        heal(current, findings, round_no) 返回本轮自愈后的工件；
        返回 (工件, 迭代次数, 是否收敛, 残差 findings)。
        """
        current = artifact
        iterations = 0
        residual: List[Any] = []
        converged = False
        limit = self.MAX_ATTEMPTS if max_rounds is None else int(max_rounds)
        for _ in range(limit):
            iterations += 1
            before = snapshot(current) if snapshot else None
            findings = audit(current)
            current = heal(current, findings, iterations)
            residual = audit(current)
            if not residual:
                converged = True
                break
            if snapshot is not None and snapshot(current) == before:
                break
        return current, iterations, converged, residual

    # ------------------------------------------------------------------ #
    # 结果记录与落盘
    # ------------------------------------------------------------------ #
    @staticmethod
    def _snapshot(payload: Any) -> str:
        return json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)

    @classmethod
    def _digest(cls, payload: Any, length: Optional[int] = None) -> str:
        digest = hashlib.sha256(cls._snapshot(payload).encode("utf-8")).hexdigest()
        return digest[:length] if length else digest

    @staticmethod
    def _persist_json(payload: Any, path: str, indent: int = 2) -> str:
        """UTF-8 + 父目录自建的 JSON 工件落盘。"""
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=indent)
        return path


__all__ = ["ReflexiveHealerCore"]
