# -*- coding: utf-8 -*-
"""r08 薄适配器 → shared.engines.telemetry_watchdog.TelemetryCore。

L10 工业容灾层 (Watchdog Circuit Breaker & Telemetry)：
三态看门狗熔断、指数退避重试与全链路遥测。保留原类名与方法签名。
"""
from __future__ import annotations

import hashlib
import os
import random
import time
from typing import Any, Callable, Dict, Optional

from shared.engines.telemetry_watchdog import TelemetryCore

_ROLE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class WatchdogBreaker(TelemetryCore):
    """看门狗熔断器：状态机 (CLOSED -> OPEN -> HALF_OPEN)。"""

    STATE_FIELD = "state"
    FAILURE_FIELD = "failure_count"
    OPENED_FIELD = "last_failure_time"
    OPENED_INIT = 0.0
    THRESHOLD_ATTR = "failure_threshold"
    RECOVERY_ATTR = "reset_timeout_sec"
    CLOCK = staticmethod(time.time)
    OPENED_ON_FAILURE = True
    RECOVERY_INCLUSIVE = False
    SUCCESS_MODE = "half_open_only"
    SUCCESS_RESET_IN_CLOSED = False
    SUCCESS_TRANSITION = "never"
    OPEN_MESSAGE = "熔断器处于 OPEN 状态，拒绝执行外部高风险调用"

    def __init__(self, failure_threshold: int = 3, reset_timeout_sec: float = 10.0):
        self.failure_threshold = failure_threshold
        self.reset_timeout_sec = reset_timeout_sec
        self._cb_reset_state()

    def call(self, fn: Callable[..., Any], *args, **kwargs) -> Any:
        return self._cb_call(fn, *args, **kwargs)

    def execute_with_retry(self, fn: Callable[..., Any], max_retries: int = 3,
                           base_delay: float = 0.05) -> Any:
        """指数退避带抖动重试。"""
        last_exc = None
        for attempt in range(max_retries):
            try:
                return fn()
            except Exception as e:
                last_exc = e
                if attempt == max_retries - 1:
                    break
                jitter = random.uniform(0.8, 1.2)
                sleep_time = (base_delay * (2 ** attempt)) * jitter
                time.sleep(sleep_time)
        raise last_exc


class TelemetryTracer(TelemetryCore):
    """全链路工业遥测追踪器。"""

    def __init__(self, telemetry_file: Optional[str] = None):
        if telemetry_file is None:
            telemetry_file = self._role_default_path(_ROLE_DIR)
        self.telemetry_file = telemetry_file
        os.makedirs(os.path.dirname(self.telemetry_file), exist_ok=True)

    def record_span(self, name: str, duration_ms: float, status: str,
                    payload_str: str = "",
                    metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """记录 Span 遥测日志并追加写入 JSONL。"""
        now = time.time()
        span_id = hashlib.md5(f"{name}_{now}_{random.random()}".encode()).hexdigest()[:16]
        trace_id = hashlib.sha256(f"{name}_{now}".encode()).hexdigest()[:32]
        payload_hash = (hashlib.sha256(payload_str.encode()).hexdigest()[:12]
                        if payload_str else "N/A")

        span_record = {
            "trace_id": trace_id,
            "span_id": span_id,
            "name": name,
            "timestamp": now,
            "duration_ms": round(duration_ms, 2),
            "status": status,
            "payload_sha256": payload_hash,
            "metadata": metadata or {},
        }
        return self._append_jsonl(self.telemetry_file, span_record)
