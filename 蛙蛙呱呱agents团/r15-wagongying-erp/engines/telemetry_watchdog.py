# -*- coding: utf-8 -*-
"""r15 薄适配器 → shared.engines.telemetry_watchdog.TelemetryCore。

[L10] 工业容灾层：三态熔断看门狗、抖动重试与全链路遥测追踪。
保留原类名 ERPTelemetryWatchdog / WatchdogBreaker / TelemetryTracer 与遥测字段。
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
from core.base.workspace import role_workspace  # noqa: E402

import time
import uuid
from typing import Any, Callable, Dict, Optional

from shared.engines.telemetry_watchdog import TelemetryCore

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_WS = os.path.join(role_workspace(_HERE))
TELEMETRY_LOG = os.path.join(_WS, "telemetry.jsonl")


class WatchdogBreaker(TelemetryCore):
    """三态看门狗熔断器 (CLOSED -> OPEN -> HALF_OPEN -> CLOSED)。"""

    STATE_FIELD = "state"
    FAILURE_FIELD = "failure_count"
    OPENED_FIELD = "last_failure_time"
    OPENED_INIT = 0.0
    THRESHOLD_ATTR = "failure_threshold"
    RECOVERY_ATTR = "recovery_timeout_sec"
    CLOCK = staticmethod(time.time)
    OPENED_ON_FAILURE = True
    RECOVERY_INCLUSIVE = True
    SUCCESS_MODE = "always"
    SUCCESS_TRANSITION = "always"

    def __init__(self, failure_threshold: int = 3, recovery_timeout_sec: float = 2.0):
        self.failure_threshold = failure_threshold
        self.recovery_timeout_sec = recovery_timeout_sec
        self._cb_reset_state()

    record_success = TelemetryCore._cb_record_success
    record_failure = TelemetryCore._cb_record_failure
    can_execute = TelemetryCore._cb_can_execute


class TelemetryTracer(TelemetryCore):
    """全链路结构化遥测追踪器，追加写入 workspace/telemetry.jsonl。"""

    def __init__(self, log_path: str = TELEMETRY_LOG):
        self.log_path = log_path
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)

    def trace(
        self,
        action: str,
        duration_ms: float,
        status: str,
        payload: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
    ) -> Dict[str, Any]:
        trace_id = str(uuid.uuid4())
        span_id = str(uuid.uuid4())[:8]
        payload_str = json.dumps(payload or {}, ensure_ascii=False)
        sha256 = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()[:16]

        record = {
            "trace_id": trace_id,
            "span_id": span_id,
            "role": "r15-wagongying-erp",
            "action": action,
            "timestamp": datetime.datetime.now().isoformat(),
            "duration_ms": round(duration_ms, 2),
            "status": status,
            "payload_sha256": sha256,
            "error": error,
        }
        return self._append_jsonl(self.log_path, record)


class ERPTelemetryWatchdog(TelemetryCore):
    """供应链容灾看门狗总调度器。"""

    def __init__(self, log_path: str = TELEMETRY_LOG):
        self.breaker = WatchdogBreaker()
        self.tracer = TelemetryTracer(log_path)

    execute_with_resilience = TelemetryCore._execute_envelope
    probe_health = TelemetryCore._probe_envelope
