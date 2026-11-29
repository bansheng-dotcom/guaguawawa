# -*- coding: utf-8 -*-
"""r10 薄适配器 → shared.engines.telemetry_watchdog.TelemetryCore。

R10 视觉设计官 · L10 工业容灾与全链路可观测层：
三态熔断、全抖动指数退避与 telemetry.jsonl 遥测。保留原类名与模块常量。
"""
from __future__ import annotations

import datetime
import json
import os
import random
import time
import uuid
from typing import Any, Callable, Dict, Optional

from core.base.workspace import role_workspace  # noqa: E402

from shared.engines.telemetry_watchdog import TelemetryCore

HERE = os.path.dirname(os.path.abspath(__file__))
AGENT_DIR = os.path.dirname(HERE)
DEFAULT_TELEMETRY_LOG = os.path.join(role_workspace(AGENT_DIR), "telemetry.jsonl")


class WatchdogBreaker(TelemetryCore):
    """三态看门狗熔断器。"""

    STATE_CLOSED = "CLOSED"
    STATE_OPEN = "OPEN"
    STATE_HALF_OPEN = "HALF_OPEN"

    STATE_FIELD = "state"
    FAILURE_FIELD = "failure_count"
    OPENED_FIELD = "last_state_change"
    THRESHOLD_ATTR = "failure_threshold"
    RECOVERY_ATTR = "cooldown_seconds"
    CLOCK = staticmethod(time.time)
    OPENED_ON_FAILURE = False
    RECOVERY_INCLUSIVE = False
    SUCCESS_MODE = "half_open_only"
    SUCCESS_RESET_IN_CLOSED = False
    SUCCESS_TRANSITION = "never"
    OPEN_MESSAGE = "熔断器处于 OPEN 状态，保护性拒绝执行！"

    def __init__(self, failure_threshold: int = 3, cooldown_seconds: float = 5.0):
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self._cb_reset_state(opened=time.time())

    def call(self, func: Callable, *args, **kwargs) -> Any:
        return self._cb_call(func, *args, **kwargs)

    def execute_with_retry(self, func: Callable, max_retries: int = 3,
                           base_delay: float = 0.05) -> Any:
        """指数退避带随机抖动重试。"""
        last_exc = None
        for attempt in range(1, max_retries + 1):
            try:
                return self.call(func)
            except Exception as e:
                last_exc = e
                if attempt == max_retries:
                    raise
                sleep_time = ((base_delay * (2 ** (attempt - 1)))
                              + random.uniform(0.005, 0.02))
                time.sleep(sleep_time)
        raise last_exc


class TelemetryTracer(TelemetryCore):
    """全链路可观测遥测日志收集器。"""

    def __init__(self, log_path: str = DEFAULT_TELEMETRY_LOG):
        self.log_path = log_path

    def record_span(self, name: str, duration_ms: float, status: str = "SUCCESS",
                    details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """记录单次遥测跨度并追加到 telemetry.jsonl。"""
        span = {
            "trace_id": uuid.uuid4().hex[:16],
            "span_id": uuid.uuid4().hex[:8],
            "name": name,
            "duration_ms": round(duration_ms, 2),
            "status": status,
            "timestamp": datetime.datetime.now().isoformat(),
            "details": details or {},
        }
        return self._append_jsonl(self.log_path, span)
