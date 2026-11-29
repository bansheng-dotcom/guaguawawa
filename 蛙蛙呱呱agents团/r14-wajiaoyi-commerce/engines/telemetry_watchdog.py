# -*- coding: utf-8 -*-
"""r14 薄适配器 → shared.engines.telemetry_watchdog.TelemetryCore。

[L10] 工业容灾层：三态看门狗熔断、抖动重试与全链路遥测引擎。
保留原类名（WatchdogBreaker / TelemetryTracer / CommerceTelemetryWatchdog）与遥测字段。
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
from core.base.workspace import role_workspace  # noqa: E402

import random
import time
from typing import Any, Callable, Dict, Optional

from shared.engines.telemetry_watchdog import TelemetryCore

_HERE = os.path.dirname(os.path.abspath(__file__))
_PARENT = os.path.dirname(_HERE)
DEFAULT_TELEMETRY_FILE = os.path.join(role_workspace(_PARENT), "telemetry.jsonl")


class WatchdogBreaker(TelemetryCore):
    """三态看门狗断路熔断器。"""

    STATE_FIELD = "state"
    FAILURE_FIELD = "failure_count"
    OPENED_FIELD = "last_failure_time"
    THRESHOLD_ATTR = "failure_threshold"
    RECOVERY_ATTR = "recovery_time_sec"
    CLOCK = staticmethod(time.time)
    OPENED_ON_FAILURE = True
    RECOVERY_INCLUSIVE = True
    SUCCESS_MODE = "half_open_only"
    SUCCESS_RESET_IN_CLOSED = False
    SUCCESS_TRANSITION = "never"
    OPEN_MESSAGE = "[CIRCUIT BREAKER OPEN] 支付/交易网关服务熔断处于打开状态，快速失败！"

    def __init__(self, failure_threshold: int = 3, recovery_time_sec: float = 2.0):
        self.state = "CLOSED"
        self.failure_threshold = failure_threshold
        self.recovery_time_sec = recovery_time_sec
        self.failure_count = 0
        self.last_failure_time: Optional[float] = None

    def call(self, func: Callable, *args, **kwargs) -> Any:
        return self._cb_call(func, *args, **kwargs)


class TelemetryTracer(TelemetryCore):
    """全链路遥测追踪器。"""

    def __init__(self, log_file: str = DEFAULT_TELEMETRY_FILE):
        self.log_file = log_file

    def record_span(
        self, span_name: str, duration_ms: float, status: str = "OK",
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """记录一条结构化遥测跨度事件。"""
        now = datetime.datetime.now()
        trace_id = hashlib.sha256(
            f"{span_name}_{now.isoformat()}_{random.random()}".encode()).hexdigest()[:16]
        span_id = hashlib.sha256(
            f"{span_name}_{random.random()}".encode()).hexdigest()[:8]

        entry = {
            "timestamp": now.isoformat(),
            "trace_id": trace_id,
            "span_id": span_id,
            "span_name": span_name,
            "duration_ms": round(duration_ms, 2),
            "status": status,
            "metadata": metadata or {},
        }

        os.makedirs(os.path.dirname(self.log_file), exist_ok=True)
        return self._append_jsonl(self.log_file, entry)


class CommerceTelemetryWatchdog(TelemetryCore):
    """交易工业级看门狗与容灾重试中枢。"""

    def __init__(self, log_file: str = DEFAULT_TELEMETRY_FILE):
        self.breaker = WatchdogBreaker()
        self.tracer = TelemetryTracer(log_file)

    def execute_with_retry(
        self,
        func: Callable,
        max_retries: int = 3,
        base_delay: float = 0.05,
        max_delay: float = 0.5,
    ) -> Any:
        """带 Full Jitter 的指数退避重试执行器。"""
        last_exc = None
        for attempt in range(max_retries):
            try:
                return func()
            except Exception as e:
                last_exc = e
                if attempt == max_retries - 1:
                    break
                backoff = min(max_delay, base_delay * (2 ** attempt))
                sleep_time = random.uniform(0, backoff)
                time.sleep(sleep_time)

        raise last_exc or RuntimeError("Execution failed after retries")

    def call_protected(
        self,
        span_name: str,
        func: Callable,
        *args,
        **kwargs,
    ) -> Any:
        """受看门狗与遥测双重保护的调用入口。"""
        t0 = time.time()
        status = "OK"
        try:
            res = self.breaker.call(func, *args, **kwargs)
            return res
        except Exception as e:
            status = f"ERROR: {type(e).__name__}"
            raise e
        finally:
            dur = (time.time() - t0) * 1000.0
            self.tracer.record_span(span_name, dur, status=status)
