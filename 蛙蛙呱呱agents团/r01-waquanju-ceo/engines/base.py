# -*- coding: utf-8 -*-
"""R01 蛙全局 CEO 决策编排引擎底层接口规范与数据契约。

实现已收口到 `shared/engines/base.py`（2026-12-15）：本文件只保留
「本角色的类名 → 公共 BaseEngine」的别名，避免五份复制的契约漂移。
"""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from shared.engines.base import (BaseEngine, EngineProbeResult,  # noqa: E402,F401
                                 ExecutionResult)

BaseDecisionEngine = BaseEngine
