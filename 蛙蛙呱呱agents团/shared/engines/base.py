# -*- coding: utf-8 -*-
"""角色引擎的公共契约：probe / execute / degrade 三件套 + 结果数据类。

2026-12-15 收口：r01/r02/r03/r05 各自的 `engines/base.py` 曾是同一份代码的
五次复制（只有 Base*Engine 的类名与 docstring 不同）。现在实现只在这里，
角色目录里的 `engines/base.py` 只保留「本角色的类名 → BaseEngine」的别名，
跨角色串味与五处漂移同时消失。
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class EngineProbeResult:
    engine_name: str
    available: bool
    status_code: int = 200
    latency_ms: float = 0.0
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ExecutionResult:
    ok: bool
    data: Dict[str, Any] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    latency_ms: float = 0.0
    engine: str = "base"


class BaseEngine(ABC):
    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def probe(self) -> EngineProbeResult:
        """检查引擎及后端依赖健康状态。"""
        pass

    @abstractmethod
    def execute(self, action: str, payload: Dict[str, Any]) -> ExecutionResult:
        """执行本角色的确定性动作。"""
        pass
