# -*- coding: utf-8 -*-
"""r17 薄适配器 → shared.engines.telemetry_watchdog.TelemetryCore。

[L10] 工业容灾层：三态看门狗熔断、指数抖动重试与全链路遥测追踪。
保留原类名 AutomationTelemetryWatchdog / WatchdogBreaker / TelemetryTracer 与遥测字段。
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

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_WS = os.path.join(role_workspace(_HERE))
TELEMETRY_LOG = os.path.join(_WS, "telemetry.jsonl")


class WatchdogBreaker(TelemetryCore):
    """工业级三态熔断看门狗 (CLOSED / OPEN / HALF_OPEN)。"""

    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"

    STATE_FIELD = "state"
    FAILURE_FIELD = "failure_count"
    OPENED_FIELD = "last_state_change"
    THRESHOLD_ATTR = "failure_threshold"
    RECOVERY_ATTR = "recovery_timeout_sec"
    CLOCK = staticmethod(time.time)
    OPENED_ON_FAILURE = False
    RECOVERY_INCLUSIVE = False
    SUCCESS_MODE = "always"
    SUCCESS_TRANSITION = "always"
    SUCCESS_TOUCH_OPENED = True

    def __init__(self, failure_threshold: int = 3, recovery_timeout_sec: float = 2.0):
        self.failure_threshold = failure_threshold
        self.recovery_timeout_sec = recovery_timeout_sec
        self._cb_reset_state(opened=time.time())

    record_success = TelemetryCore._cb_record_success
    record_failure = TelemetryCore._cb_record_failure
    can_execute = TelemetryCore._cb_can_execute


class TelemetryTracer(TelemetryCore):
    """全链路遥测追踪日志记录器 (落盘至 workspace/telemetry.jsonl)。"""

    def __init__(self, log_path: str = TELEMETRY_LOG):
        self.log_path = log_path
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)

    def log_event(self, trace_id: str, action: str, status: str, elapsed_ms: int,
                  payload_snippet: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """记录一条结构化遥测事件。"""
        entry = {
            "trace_id": trace_id,
            "span_id": f"span_{random.randint(1000, 9999)}",
            "timestamp": datetime.datetime.now().isoformat(),
            "role": "r17-wazhiwang-automation",
            "action": action,
            "status": status,
            "elapsed_ms": elapsed_ms,
            "sha256": hashlib.sha256(
                json.dumps(payload_snippet or {}, sort_keys=True).encode("utf-8")
            ).hexdigest()[:16],
        }
        return self._append_jsonl(self.log_path, entry)


class AutomationTelemetryWatchdog(TelemetryCore):
    """自动化容灾管理总成。"""

    def __init__(self, log_path: str = TELEMETRY_LOG):
        self.breaker = WatchdogBreaker()
        self.tracer = TelemetryTracer(log_path)

    def execute_with_resilience(
        self,
        func: Callable[[], Any],
        action_name: str = "workflow_action",
        max_retries: int = 3,
        base_delay_sec: float = 0.05,
    ) -> Any:
        """带熔断与指数退避带全抖动 (Full Jitter) 的高可用执行封装。"""
        trace_id = f"trace_r17_{int(time.time()*1000)}"
        t0 = time.time()

        if not self.breaker.can_execute():
            self.tracer.log_event(trace_id, action_name, "BREAKER_OPEN_REJECTED", 0)
            raise RuntimeError(f"熔断器当前处于 OPEN 状态，拒绝执行高风险请求: {action_name}")

        attempt = 0
        last_err = None

        while attempt <= max_retries:
            attempt += 1
            try:
                res = func()
                elapsed = int((time.time() - t0) * 1000)
                self.breaker.record_success()
                self.tracer.log_event(trace_id, action_name, "SUCCESS", elapsed)
                return res
            except Exception as e:
                last_err = e
                self.breaker.record_failure()
                if attempt <= max_retries:
                    cap = 1.0
                    sleep_time = random.uniform(
                        0, min(cap, base_delay_sec * (2 ** (attempt - 1))))
                    time.sleep(sleep_time)

        elapsed = int((time.time() - t0) * 1000)
        self.tracer.log_event(trace_id, action_name, "FAILED_EXHAUSTED", elapsed,
                              {"error": str(last_err)})
        raise RuntimeError(f"在 {max_retries} 次重试后执行依然失败: {last_err}") from last_err
