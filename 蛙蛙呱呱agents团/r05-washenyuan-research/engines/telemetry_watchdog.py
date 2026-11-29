# -*- coding: utf-8 -*-
"""r05 薄适配器 → shared.engines.telemetry_watchdog.TelemetryCore。

L10 工业容灾层：三态熔断、真超时看门狗、全抖动指数退避与 Trace/Span 遥测。
保留原类名（CircuitBreaker / RetryPolicy / WatchdogRunner / TelemetryTracer）与
模块级异常（CircuitOpenError / TaskTimeout / RetryExhausted），逻辑由共享内核承载。
"""
from __future__ import annotations

import time
from typing import Any, Callable, Dict, List, Optional

from shared.engines.telemetry_watchdog import TelemetryCore


class CircuitOpenError(Exception):
    """熔断器处于 OPEN 状态，本次调用被快速失败（未触达上游）。"""


class TaskTimeout(Exception):
    """看门狗硬超时：任务超过 timeout_sec 仍未返回，已放弃等待。"""


class RetryExhausted(Exception):
    """重试策略用完所有尝试次数仍未成功。"""


class CircuitBreaker(TelemetryCore):
    """CLOSED / OPEN / HALF_OPEN 三态熔断器。"""

    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"

    STATE_FIELD = "_state"
    FAILURE_FIELD = "_failures"
    OPENED_FIELD = "_opened_at"
    OPENED_INIT = 0.0
    THRESHOLD_ATTR = "failure_threshold"
    RECOVERY_ATTR = "cooldown_sec"
    CLOCK = staticmethod(time.monotonic)
    OPENED_ON_FAILURE = False
    RECOVERY_INCLUSIVE = True
    SUCCESS_MODE = "always"
    SUCCESS_TRANSITION = "always"
    OPEN_EXC = CircuitOpenError
    OPEN_MESSAGE = "熔断器 OPEN，快速失败（剩余冷却 {remaining:.3f}s）"

    def __init__(self, failure_threshold: int = 3, cooldown_sec: float = 30.0):
        self.failure_threshold = max(1, int(failure_threshold))
        self.cooldown_sec = float(cooldown_sec)
        self._cb_reset_state()

    @property
    def state(self) -> str:
        """当前状态；OPEN 且冷却到期时惰性切换为 HALF_OPEN（放行一次试探）。"""
        return self._cb_get_state()

    @property
    def failure_count(self) -> int:
        return self._failures

    def reset(self) -> None:
        """人工复位到 CLOSED（发布回滚后的运维入口）。"""
        self._cb_reset()

    def call(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """受熔断保护的调用：OPEN 直接抛 CircuitOpenError，成功即恢复。"""
        return self._cb_call(fn, *args, **kwargs)


class RetryPolicy(TelemetryCore):
    """带指数退避与 full jitter 的重试策略（记录真实等待序列）。"""

    RETRY_EXC = RetryExhausted
    RETRY_MESSAGE = "重试 {attempts} 次仍失败：{error}"

    def __init__(self, max_attempts: int = 3, base_delay: float = 0.05,
                 max_delay: float = 2.0, jitter: bool = True,
                 sleep: Callable[[float], Any] = time.sleep):
        self.max_attempts = max(1, int(max_attempts))
        self.base_delay = float(base_delay)
        self.max_delay = float(max_delay)
        self.jitter = bool(jitter)
        self.sleep = sleep
        self.last_delays: List[float] = []

    def _delay_for(self, attempt: int) -> float:
        return self._retry_policy_delay(attempt)

    def run(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """执行 fn，失败按退避重试；全部失败抛 RetryExhausted。"""
        return self._retry_policy_run(fn, *args, **kwargs)


class WatchdogRunner(TelemetryCore):
    """真超时看门狗：独立线程执行 + 超时即放弃等待。"""

    def __init__(self, timeout_sec: float = 30.0):
        self.timeout_sec = float(timeout_sec)

    def run(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """在受控线程中执行；超过 timeout_sec 抛 TaskTimeout 并放弃等待。"""
        outcome = self._run_thread_deadline(fn, self.timeout_sec, args, kwargs)
        if outcome["status"] == "TIMEOUT":
            raise TaskTimeout(f"任务超过 {self.timeout_sec}s 硬超时，已放弃等待")
        if outcome["status"] == "ERROR":
            raise outcome["error"]
        return outcome["value"]


class TelemetryTracer(TelemetryCore):
    """Trace/Span 遥测：上下文管理器产出 record，退出时追加一行 JSONL。"""

    def __init__(self, log_path: str):
        self._tracer_init(log_path)

    span = TelemetryCore._span_ctx
    health = TelemetryCore._jsonl_health
