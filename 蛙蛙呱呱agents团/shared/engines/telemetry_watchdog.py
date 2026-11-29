# -*- coding: utf-8 -*-
"""L10 工业容灾层（共享实现）：三态熔断 + 全抖动退避 + Trace/Span 遥测。

收敛来源：r12-wayingliu-growth（行为更稳健：getattr 兜底、metadata 可选）。
角色适配器：
  - r11: ContentTelemetryWatchdog
  - r12: GrowthTelemetryWatchdog
两者均为本类的别名，不再保留整份副本。

第二轮收敛（2026-11-29）：其余 14 个角色的 telemetry_watchdog 语义统一到
`TelemetryCore` 参数化基类。角色差异全部下沉为类属性（ROLE / STATE_PATH /
FAIL_THRESHOLD / RECOVERY_SECONDS / WINDOW_SIZE / EVENT_PREFIX 以及熔断字段名、
半开策略、遥测记录槽位等），角色文件只保留原类名、原方法名与薄委托。
"""
from __future__ import annotations

import contextlib
import datetime
import hashlib
import json
import os
import random
import threading
import time
import uuid
from collections import deque
from typing import Any, Callable, Dict, Iterator, List, Optional

from core.base.workspace import role_workspace


class TelemetryWatchdog:
    """通用看门狗：CLOSED / OPEN / HALF_OPEN 三态 + 结构化遥测。"""

    def __init__(
        self,
        failure_threshold: int = 3,
        reset_timeout_sec: float = 3.0,
        telemetry_file: Optional[str] = None,
    ) -> None:
        self.failure_threshold = failure_threshold
        self.reset_timeout_sec = reset_timeout_sec
        self.state = "CLOSED"
        self.failure_count = 0
        self.last_state_change = time.time()
        self._lock = threading.Lock()

        if not telemetry_file:
            here = os.path.dirname(os.path.abspath(__file__))
            agent_root = os.path.dirname(here)
            telemetry_file = os.path.join(role_workspace(agent_root), "telemetry.jsonl")
        self.telemetry_file = telemetry_file
        os.makedirs(os.path.dirname(self.telemetry_file), exist_ok=True)

    def get_state(self) -> str:
        with self._lock:
            now = time.time()
            if self.state == "OPEN" and (now - self.last_state_change >= self.reset_timeout_sec):
                self.state = "HALF_OPEN"
                self.last_state_change = now
            return self.state

    def record_success(self) -> None:
        with self._lock:
            if self.state == "HALF_OPEN":
                self.state = "CLOSED"
                self.failure_count = 0
                self.last_state_change = time.time()
            elif self.state == "CLOSED":
                self.failure_count = 0

    def record_failure(self) -> None:
        with self._lock:
            self.failure_count += 1
            if self.failure_count >= self.failure_threshold:
                self.state = "OPEN"
                self.last_state_change = time.time()

    def execute_with_guard(self, func: Callable, *args, **kwargs) -> Any:
        """带熔断器防护的执行守护。"""
        if self.get_state() == "OPEN":
            raise RuntimeError("[CircuitBreaker-OPEN] 熔断器处于开启状态，快速失败保护系统！")
        t0 = time.perf_counter()
        trace_id = f"trace_{uuid.uuid4().hex[:8]}"
        try:
            res = func(*args, **kwargs)
            latency_ms = (time.perf_counter() - t0) * 1000.0
            self.record_success()
            self.record_telemetry(trace_id, getattr(func, "__name__", "anonymous_action"),
                                  latency_ms, "SUCCESS", {})
            return res
        except Exception as exc:  # noqa: BLE001
            latency_ms = (time.perf_counter() - t0) * 1000.0
            self.record_failure()
            self.record_telemetry(trace_id, getattr(func, "__name__", "anonymous_action"),
                                  latency_ms, "FAILED", {"error": str(exc)})
            raise

    def retry_with_backoff(
        self,
        func: Callable,
        *args,
        max_retries: int = 3,
        base_delay: float = 0.05,
        max_delay: float = 0.5,
        **kwargs,
    ) -> Any:
        """全抖动指数退避重试（Full Jitter Exponential Backoff）。"""
        last_exc: Optional[Exception] = None
        for attempt in range(1, max_retries + 1):
            try:
                return self.execute_with_guard(func, *args, **kwargs)
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt == max_retries:
                    break
                ceiling = min(max_delay, base_delay * (2 ** attempt))
                time.sleep(random.uniform(0, ceiling))
        raise last_exc or RuntimeError("重试超限失败")

    def record_telemetry(
        self,
        trace_id: str,
        span_name: str,
        latency_ms: float,
        status: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """结构化遥测日志落盘至 telemetry.jsonl。"""
        entry = {
            "trace_id": trace_id,
            "span_name": span_name,
            "latency_ms": round(latency_ms, 2),
            "status": status,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime()),
            "metadata": metadata or {},
        }
        with open(self.telemetry_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


_UNSET = object()


class TelemetryCore:
    """参数化容灾内核：三态熔断 / 滑动窗口 / 退避 / JSONL 遥测 / 超时守护。

    设计约定：
      - 公共方法名一律以下划线开头，避免污染角色类对外暴露的 API；
      - 角色类继承本类后，用 `原方法名 = TelemetryCore._xxx` 做一行委托，
        或写 3~5 行的签名包装；
      - 角色差异全部通过类属性（见下方分组）配置，默认值与角色原实现一致。
    """

    # ------------------------------------------------------------------ #
    # 角色参数（子类覆盖；等价于旧文件里的模块级常量）
    # ------------------------------------------------------------------ #
    ROLE: str = "shared"
    STATE_PATH: Optional[str] = None          # telemetry.jsonl 默认落盘路径
    FAIL_THRESHOLD: int = 3
    RECOVERY_SECONDS: float = 3.0
    WINDOW_SIZE: int = 0
    EVENT_PREFIX: str = "trace"
    CLOCK: Callable[[], float] = staticmethod(time.monotonic)

    # 熔断状态槽位（不同角色沿用不同字段名，必须保留）
    STATE_FIELD: str = "state"
    FAILURE_FIELD: str = "failure_count"
    OPENED_FIELD: str = "opened_at"
    OPENED_INIT: Optional[float] = None
    THRESHOLD_ATTR: str = "failure_threshold"
    RECOVERY_ATTR: str = "recovery_timeout"
    HALF_OPEN_MAX_ATTR: Optional[str] = None
    HALF_OPEN_CALLS_FIELD: str = "half_open_calls"

    # 熔断策略
    OPENED_ON_FAILURE: bool = False            # 每次失败都刷新熔断时间
    RECOVERY_INCLUSIVE: bool = True            # 恢复窗口比较用 >=（否则 >）
    FAIL_ON_HALF_OPEN: bool = False            # 半开失败立即重开
    SKIP_TRIP_IF_OPEN: bool = False            # 已 OPEN 时不再刷新 opened/状态
    SUCCESS_MODE: str = "always"               # always | half_open_only
    SUCCESS_CLEAR_OPENED: bool = False
    SUCCESS_TOUCH_OPENED: bool = False
    SUCCESS_RESET_IN_CLOSED: bool = False
    SUCCESS_TRANSITION: str = "always"         # always | if_not_closed | never
    HALF_OPEN_SUCCESSES: int = 1
    HALF_OPEN_CALLS_RESET_ON_SUCCESS: bool = False

    # 状态迁移审计
    TRACE_TRANSITIONS: bool = False
    TRANSITION_FIELD: str = "transitions"
    TRANSITION_GUARD: bool = True
    TRANSITION_STYLE: str = "from_to"          # from_to | state_ts | state_at
    REASON_THRESHOLD: str = "failure_threshold_reached"
    REASON_HALF_OPEN_FAIL: str = "half_open_probe_failed"
    REASON_HALF_OPEN_ENTRY: str = "recovery_timeout_elapsed"
    REASON_SUCCESS: str = "success"

    # 熔断拒绝 / 超时异常
    OPEN_EXC: type = RuntimeError
    TIMEOUT_EXC: type = RuntimeError
    RETRY_EXC: type = RuntimeError
    OPEN_MESSAGE: str = "熔断器处于 OPEN 状态，保护性拒绝执行！"
    QUOTA_MESSAGE: str = "半开态试探额度已用尽，拒绝调用"
    RETRY_MESSAGE: str = "重试 {attempts} 次仍失败：{error}"

    # ------------------------------------------------------------------ #
    # 基础工具
    # ------------------------------------------------------------------ #
    def _now(self) -> float:
        for attr in ("_clock", "clock"):
            clock = getattr(self, attr, None)
            if callable(clock):
                return clock()
        return self.CLOCK()

    @classmethod
    def _role_default_path(cls, role_dir: str) -> str:
        return os.path.join(role_workspace(role_dir), "telemetry.jsonl")

    @staticmethod
    def _ensure_parent(path: str) -> None:
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)

    @staticmethod
    def _digest(value: Any, length: Optional[int] = None,
                sort_keys: bool = True, default: Any = str) -> str:
        raw = json.dumps(value, ensure_ascii=False, sort_keys=sort_keys, default=default)
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        return digest[:length] if length else digest

    @staticmethod
    def _sha_str(value: Any) -> str:
        raw = value if isinstance(value, (bytes, bytearray)) else str(value).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    @staticmethod
    def _token(n: int = 8) -> str:
        return uuid.uuid4().hex[:n]

    @staticmethod
    def _jitter_delay(attempt: int, base: float, cap: float,
                      rng: Optional[random.Random] = None,
                      inclusive: bool = False) -> float:
        """Full Jitter：delay ∈ [0, min(cap, base * 2**attempt)]。"""
        r = rng or random
        ceil = min(cap, base * (2 ** (attempt if inclusive else max(0, attempt))))
        return round(r.uniform(0, ceil), 6)

    # ------------------------------------------------------------------ #
    # 退避重试（策略对象 / 函数式）
    # ------------------------------------------------------------------ #
    def _retry_policy_delay(self, attempt: int) -> float:
        delay = min(self.base_delay * (2 ** (attempt - 1)), self.max_delay)
        if self.jitter:
            delay *= random.uniform(0.5, 1.0)
        return delay

    def _retry_policy_run(self, fn: Callable, *args, **kwargs) -> Any:
        self.last_delays = []
        last_error: Optional[BaseException] = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                return fn(*args, **kwargs)
            except Exception as exc:
                last_error = exc
                if attempt >= self.max_attempts:
                    break
                delay = self._retry_policy_delay(attempt)
                self.last_delays.append(delay)
                self.sleep(delay)
        detail = f"{type(last_error).__name__}: {last_error}"
        raise self.RETRY_EXC(
            self.RETRY_MESSAGE.format(attempts=self.max_attempts, error=detail)
        ) from last_error

    @staticmethod
    def _retry_envelope(fn: Callable, attempts: int = 4, base_delay: float = 0.05,
                        max_delay: float = 1.0, jitter: bool = True,
                        rng: Optional[random.Random] = None,
                        sleep: Optional[Callable[[float], None]] = None,
                        retry_on: tuple = (Exception,)) -> Dict[str, Any]:
        """指数退避 + 全抖动重试：delay_i = U(0, min(max, base * 2**i))。"""
        rng = rng or random.Random(20261110)
        sleep = sleep or time.sleep
        delays: List[float] = []
        last_error: Optional[str] = None
        attempt_used = 0
        for attempt in range(1, max(1, attempts) + 1):
            attempt_used = attempt
            try:
                return {"ok": True, "attempts": attempt, "value": fn(),
                        "delays": delays, "last_error": None}
            except retry_on as exc:  # noqa: BLE001 - 重试需捕获调用方声明的异常族
                last_error = f"{type(exc).__name__}: {exc}"
                if attempt == attempts:
                    break
                ceiling = min(max_delay, base_delay * (2 ** (attempt - 1)))
                delay = rng.uniform(0.0, ceiling) if jitter else ceiling
                delays.append(round(delay, 6))
                sleep(delay)
        return {"ok": False, "attempts": attempt_used, "value": None,
                "delays": delays, "last_error": last_error}

    def _append_jsonl(self, path: str, record: Dict[str, Any]) -> Dict[str, Any]:
        self._ensure_parent(path)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record

    @staticmethod
    def _read_jsonl(path: str, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        if not path or not os.path.exists(path):
            return []
        rows: List[Dict[str, Any]] = []
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
        return rows[-limit:] if limit else rows

    @staticmethod
    def _run_thread_deadline(fn: Callable, timeout: float, args: tuple = (),
                             kwargs: Optional[dict] = None) -> Dict[str, Any]:
        """线程级软超时：返回 status/value/error/duration_ms，不阻塞到函数结束。"""
        box: Dict[str, Any] = {}
        kwargs = kwargs or {}

        def _target() -> None:
            try:
                box["value"] = fn(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001 - 超时防护层必须兜住
                box["error"] = exc

        started = time.monotonic()
        worker = threading.Thread(target=_target, daemon=True)
        worker.start()
        worker.join(max(0.0, float(timeout)))
        elapsed_ms = round((time.monotonic() - started) * 1000.0, 3)
        if worker.is_alive():
            return {"status": "TIMEOUT", "value": None, "error": None,
                    "duration_ms": elapsed_ms}
        if "error" in box:
            return {"status": "ERROR", "value": None, "error": box["error"],
                    "duration_ms": elapsed_ms}
        return {"status": "OK", "value": box.get("value"), "error": None,
                "duration_ms": elapsed_ms}

    # ------------------------------------------------------------------ #
    # 通用三态熔断器（参数化字段名与策略）
    # ------------------------------------------------------------------ #
    def _cb_reset_state(self, opened: Any = _UNSET) -> None:
        setattr(self, self.STATE_FIELD, "CLOSED")
        setattr(self, self.FAILURE_FIELD, 0)
        setattr(self, self.OPENED_FIELD,
                self.OPENED_INIT if opened is _UNSET else opened)
        if self.HALF_OPEN_MAX_ATTR:
            setattr(self, self.HALF_OPEN_CALLS_FIELD, 0)
        if self.TRACE_TRANSITIONS:
            setattr(self, self.TRANSITION_FIELD, [])

    def _cb_threshold(self) -> int:
        return int(getattr(self, self.THRESHOLD_ATTR))

    def _cb_recovery(self) -> float:
        return float(getattr(self, self.RECOVERY_ATTR))

    def _cb_reason(self, kind: str) -> str:
        return {
            "threshold": self.REASON_THRESHOLD,
            "half_open_fail": self.REASON_HALF_OPEN_FAIL,
            "half_open_entry": self.REASON_HALF_OPEN_ENTRY,
            "success": self.REASON_SUCCESS,
        }.get(kind, kind)

    def _cb_log_transition(self, old: str, new: str, reason: str) -> None:
        if not self.TRACE_TRANSITIONS:
            return
        now = round(self._now(), 6)
        if self.TRANSITION_STYLE == "state_at":
            entry = {"state": new, "reason": reason, "at": round(now, 3)}
        elif self.TRANSITION_STYLE == "state_ts":
            entry = {"from": old, "to": new, "reason": reason, "ts": round(now, 4)}
        else:
            entry = {"from": old, "to": new, "reason": reason, "at": now}
        getattr(self, self.TRANSITION_FIELD).append(entry)

    def _cb_transition(self, new_state: str, reason: str) -> None:
        old = getattr(self, self.STATE_FIELD)
        if self.TRANSITION_GUARD and old == new_state:
            return
        self._cb_log_transition(old, new_state, reason)
        setattr(self, self.STATE_FIELD, new_state)

    def _cb_maybe_half_open(self, now: float) -> None:
        if getattr(self, self.STATE_FIELD) != "OPEN":
            return
        opened = getattr(self, self.OPENED_FIELD)
        if opened is None:
            return
        elapsed = now - opened
        recovery = self._cb_recovery()
        ready = elapsed >= recovery if self.RECOVERY_INCLUSIVE else elapsed > recovery
        if not ready:
            return
        if self.HALF_OPEN_MAX_ATTR:
            setattr(self, self.HALF_OPEN_CALLS_FIELD, 0)
        self._cb_transition("HALF_OPEN", self._cb_reason("half_open_entry"))

    def _cb_get_state(self) -> str:
        self._cb_maybe_half_open(self._now())
        return getattr(self, self.STATE_FIELD)

    def _cb_remaining(self) -> float:
        opened = getattr(self, self.OPENED_FIELD)
        if opened is None:
            return max(0.0, self._cb_recovery())
        return max(0.0, self._cb_recovery() - (self._now() - opened))

    def _cb_open_message(self) -> str:
        try:
            return self.OPEN_MESSAGE.format(
                remaining=self._cb_remaining(),
                name=getattr(self, "name", ""),
                state=getattr(self, self.STATE_FIELD),
            )
        except (KeyError, IndexError, ValueError):
            return self.OPEN_MESSAGE

    def _cb_quota_message(self) -> str:
        try:
            return self.QUOTA_MESSAGE.format(name=getattr(self, "name", ""))
        except (KeyError, IndexError, ValueError):
            return self.QUOTA_MESSAGE

    def _cb_allow(self) -> bool:
        self._cb_maybe_half_open(self._now())
        if getattr(self, self.STATE_FIELD) == "OPEN":
            return False
        if self.HALF_OPEN_MAX_ATTR and getattr(self, self.STATE_FIELD) == "HALF_OPEN":
            max_calls = int(getattr(self, self.HALF_OPEN_MAX_ATTR))
            calls = int(getattr(self, self.HALF_OPEN_CALLS_FIELD))
            if calls >= max_calls:
                return False
            setattr(self, self.HALF_OPEN_CALLS_FIELD, calls + 1)
        return True

    def _cb_can_execute(self) -> bool:
        return self._cb_allow()

    def _cb_record_success(self) -> None:
        state = getattr(self, self.STATE_FIELD)
        now = self._now()
        if self.SUCCESS_MODE == "half_open_only":
            if state == "HALF_OPEN":
                setattr(self, self.FAILURE_FIELD, 0)
                self._cb_transition("CLOSED", self._cb_reason("success"))
                if self.SUCCESS_CLEAR_OPENED:
                    setattr(self, self.OPENED_FIELD, None)
                if self.SUCCESS_TOUCH_OPENED:
                    setattr(self, self.OPENED_FIELD, now)
            elif state == "CLOSED" and self.SUCCESS_RESET_IN_CLOSED:
                setattr(self, self.FAILURE_FIELD, 0)
            return

        setattr(self, self.FAILURE_FIELD, 0)
        if self.HALF_OPEN_SUCCESSES > 1 and state == "HALF_OPEN":
            count = int(getattr(self, "consecutive_success_count", 0)) + 1
            setattr(self, "consecutive_success_count", count)
            if count >= self.HALF_OPEN_SUCCESSES:
                self._cb_transition("CLOSED", self._cb_reason("success"))
                setattr(self, "consecutive_success_count", 0)
            return
        if self.SUCCESS_TRANSITION == "always":
            self._cb_transition("CLOSED", self._cb_reason("success"))
        elif self.SUCCESS_TRANSITION == "if_not_closed" and state != "CLOSED":
            self._cb_transition("CLOSED", self._cb_reason("success"))
        if self.SUCCESS_CLEAR_OPENED:
            setattr(self, self.OPENED_FIELD, None)
        if self.SUCCESS_TOUCH_OPENED:
            setattr(self, self.OPENED_FIELD, now)
        if self.HALF_OPEN_CALLS_RESET_ON_SUCCESS and self.HALF_OPEN_MAX_ATTR:
            setattr(self, self.HALF_OPEN_CALLS_FIELD, 0)

    def _cb_record_failure(self) -> None:
        failures = int(getattr(self, self.FAILURE_FIELD)) + 1
        setattr(self, self.FAILURE_FIELD, failures)
        state = getattr(self, self.STATE_FIELD)
        now = self._now()

        if self.OPENED_ON_FAILURE and state != "OPEN":
            setattr(self, self.OPENED_FIELD, now)

        if self.FAIL_ON_HALF_OPEN and state == "HALF_OPEN":
            setattr(self, self.OPENED_FIELD, now)
            self._cb_transition("OPEN", self._cb_reason("half_open_fail"))
            return

        if failures >= self._cb_threshold():
            if state == "OPEN" and self.SKIP_TRIP_IF_OPEN:
                return
            setattr(self, self.OPENED_FIELD, now)
            self._cb_transition("OPEN", self._cb_reason("threshold"))

    def _cb_call(self, fn: Callable, *args, **kwargs) -> Any:
        state = self._cb_get_state()
        if state == "OPEN":
            raise self.OPEN_EXC(self._cb_open_message())
        if self.HALF_OPEN_MAX_ATTR and state == "HALF_OPEN":
            max_calls = int(getattr(self, self.HALF_OPEN_MAX_ATTR))
            calls = int(getattr(self, self.HALF_OPEN_CALLS_FIELD))
            if calls >= max_calls:
                raise self.OPEN_EXC(self._cb_quota_message())
            setattr(self, self.HALF_OPEN_CALLS_FIELD, calls + 1)
        try:
            value = fn(*args, **kwargs)
        except Exception:
            self._cb_record_failure()
            raise
        self._cb_record_success()
        return value

    def _cb_reset(self) -> None:
        self._cb_reset_state()

    # ------------------------------------------------------------------ #
    # 计数滑动窗口熔断器（r06：失败率 + 半开连续成功阈值 + 指标计数）
    # ------------------------------------------------------------------ #
    def _cbw_init(self, failure_threshold: int, reset_timeout_sec: float,
                  half_open_success_threshold: int, window_size: int,
                  failure_ratio_threshold: float, min_calls_in_window: int) -> None:
        self.failure_threshold = failure_threshold
        self.reset_timeout_sec = reset_timeout_sec
        self.half_open_success_threshold = half_open_success_threshold
        self.window_size = window_size
        self.failure_ratio_threshold = failure_ratio_threshold
        self.min_calls_in_window = min_calls_in_window

        self.failure_count = 0
        self.consecutive_success_count = 0
        self.state = "CLOSED"
        self.last_state_change = time.time()
        self._outcomes: deque = deque(maxlen=window_size)
        self.metrics = {
            "total_calls": 0,
            "successful_calls": 0,
            "failed_calls": 0,
            "rejected_calls": 0,
            "timeout_calls": 0,
            "tripped_count": 0,
        }
        self._lock = threading.Lock()

    def _cbw_window_stats(self) -> Dict[str, Any]:
        with self._lock:
            outcomes = list(self._outcomes)
        failures = sum(1 for ok in outcomes if not ok)
        ratio = (failures / len(outcomes)) if outcomes else 0.0
        return {
            "window_size": self.window_size,
            "observed": len(outcomes),
            "failures": failures,
            "failure_ratio": round(ratio, 4),
            "threshold": self.failure_ratio_threshold,
            "state": self.state,
        }

    def _cbw_evaluate(self, now: float) -> None:
        if self.state == "OPEN":
            if now - self.last_state_change >= self.reset_timeout_sec:
                self.state = "HALF_OPEN"
                self.consecutive_success_count = 0
                self.last_state_change = now

    def _cbw_get_state(self) -> str:
        with self._lock:
            self._cbw_evaluate(time.time())
            return self.state

    def _cbw_execute_guard(self, func: Callable, args: tuple = (),
                           kwargs: Optional[dict] = None,
                           timeout_sec: float = 0.0) -> Any:
        kwargs = kwargs or {}
        now = time.time()

        with self._lock:
            self.metrics["total_calls"] += 1
            self._cbw_evaluate(now)
            if self.state == "OPEN":
                self.metrics["rejected_calls"] += 1
                raise RuntimeError(
                    "CircuitBreaker is OPEN: operation rejected for self-protection")

        if timeout_sec and timeout_sec > 0:
            result_container: List[Any] = []
            exc_container: List[Exception] = []

            def _worker():
                try:
                    result_container.append(func(*args, **kwargs))
                except Exception as exc:  # noqa: BLE001
                    exc_container.append(exc)

            thread = threading.Thread(target=_worker, daemon=True)
            thread.start()
            thread.join(timeout=timeout_sec)

            if thread.is_alive():
                with self._lock:
                    self.metrics["failed_calls"] += 1
                    self.metrics["timeout_calls"] += 1
                    self.failure_count += 1
                    if self.failure_count >= self.failure_threshold:
                        self.state = "OPEN"
                        self.metrics["tripped_count"] += 1
                        self.last_state_change = time.time()
                raise self.TIMEOUT_EXC(
                    f"Task exceeded hard watchdog limit of {timeout_sec}s")

            if exc_container:
                self._cbw_record_failure(exc_container[0])
                raise exc_container[0]

            self._cbw_record_success()
            return result_container[0] if result_container else None

        try:
            res = func(*args, **kwargs)
            self._cbw_record_success()
            return res
        except Exception as exc:
            self._cbw_record_failure(exc)
            raise exc

    def _cbw_record_success(self) -> None:
        with self._lock:
            self.metrics["successful_calls"] += 1
            self._outcomes.append(True)
            if self.state == "HALF_OPEN":
                self.consecutive_success_count += 1
                if self.consecutive_success_count >= self.half_open_success_threshold:
                    self.state = "CLOSED"
                    self.failure_count = 0
                    self.consecutive_success_count = 0
                    self._outcomes.clear()
                    self.last_state_change = time.time()
            elif self.state == "CLOSED":
                self.failure_count = 0

    def _cbw_record_failure(self, exc: Exception) -> None:
        with self._lock:
            self.metrics["failed_calls"] += 1
            self.failure_count += 1
            self._outcomes.append(False)
            observed = len(self._outcomes)
            ratio = (sum(1 for ok in self._outcomes if not ok) / observed
                     if observed else 0.0)
            ratio_tripped = (observed >= self.min_calls_in_window
                             and ratio >= self.failure_ratio_threshold)
            if (self.state == "HALF_OPEN" or ratio_tripped
                    or self.failure_count >= self.failure_threshold):
                self.state = "OPEN"
                self.metrics["tripped_count"] += 1
                self.last_state_change = time.time()

    def _cbw_retry_with_backoff(self, func: Callable, max_retries: int = 3,
                                base_delay: float = 0.05, max_delay: float = 2.0,
                                retryable_exceptions: tuple = (Exception,)) -> Any:
        last_exc = None
        for attempt in range(max_retries):
            try:
                return func()
            except retryable_exceptions as exc:
                last_exc = exc
                if attempt == max_retries - 1:
                    break
                exp_delay = min(max_delay, base_delay * (2 ** attempt))
                time.sleep(random.uniform(0.0, exp_delay))
            except Exception as non_retryable:
                raise non_retryable
        raise RuntimeError(f"Exceeded max retries ({max_retries}): {last_exc}")

    def _cbw_reset(self) -> None:
        with self._lock:
            self.state = "CLOSED"
            self.failure_count = 0
            self.consecutive_success_count = 0
            self._outcomes.clear()
            self.last_state_change = time.time()

    def _cbw_run_isolated(self, argv: List[str], timeout_sec: float = 10.0,
                          cwd: Optional[str] = None) -> Dict[str, Any]:
        import subprocess
        t0 = time.perf_counter()
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        with self._lock:
            self.metrics["total_calls"] += 1
        try:
            proc = subprocess.run(
                argv, cwd=cwd, capture_output=True, text=True,
                encoding="utf-8", errors="replace", env=env, timeout=timeout_sec,
            )
            duration = round((time.perf_counter() - t0) * 1000.0, 3)
            status = "OK" if proc.returncode == 0 else "FAILED"
            with self._lock:
                self.metrics["successful_calls" if proc.returncode == 0
                             else "failed_calls"] += 1
                self._outcomes.append(proc.returncode == 0)
            return {
                "status": status,
                "returncode": proc.returncode,
                "duration_ms": duration,
                "stdout_tail": (proc.stdout or "").strip()[-500:],
                "stderr_tail": (proc.stderr or "").strip()[-500:],
                "isolated": True,
            }
        except subprocess.TimeoutExpired as exc:
            duration = round((time.perf_counter() - t0) * 1000.0, 3)
            with self._lock:
                self.metrics["failed_calls"] += 1
                self.metrics["timeout_calls"] += 1
                self._outcomes.append(False)
            return {
                "status": "TIMEOUT",
                "returncode": None,
                "duration_ms": duration,
                "stdout_tail": (exc.stdout or "")[-500:]
                if isinstance(exc.stdout, str) else "",
                "stderr_tail": f"killed after {timeout_sec}s hard limit",
                "isolated": True,
            }

    def _cbw_execute_with_budget(self, func: Callable, budget_sec: float,
                                 args: tuple = (), kwargs: Optional[dict] = None
                                 ) -> Dict[str, Any]:
        started = time.perf_counter()
        result = self._cbw_execute_guard(func, args=args, kwargs=kwargs or {},
                                         timeout_sec=budget_sec)
        elapsed = time.perf_counter() - started
        return {
            "result": result,
            "budget_sec": budget_sec,
            "remaining_sec": round(max(0.0, budget_sec - elapsed), 4),
            "elapsed_sec": round(elapsed, 4),
        }

    # ------------------------------------------------------------------ #
    # 时间滑动窗口熔断器（r19 Cicyle 2：按时间窗失败率 + 半开探测配额）
    # ------------------------------------------------------------------ #
    def _sw_init(self, window_sec: float, failure_rate_threshold: float,
                 min_samples: int, recovery_timeout_sec: float,
                 half_open_max_probes: int, clock: Optional[Callable[[], float]]
                 ) -> None:
        self.window_sec = float(window_sec)
        self.failure_rate_threshold = float(failure_rate_threshold)
        self.min_samples = max(1, int(min_samples))
        self.recovery_timeout_sec = float(recovery_timeout_sec)
        self.half_open_max_probes = max(1, int(half_open_max_probes))
        self._clock = clock or time.monotonic
        self._events: deque = deque()
        self.state = "CLOSED"
        self.opened_at: Optional[float] = None
        self.probes = 0
        self.transitions: List[Dict[str, Any]] = []

    def _sw_transition(self, new_state: str, reason: str) -> None:
        if new_state != self.state:
            self.transitions.append({"from": self.state, "to": new_state,
                                     "reason": reason,
                                     "ts": round(self._clock(), 4)})
            self.state = new_state

    def _sw_prune(self, now: float) -> None:
        while self._events and self._events[0][0] <= now - self.window_sec:
            self._events.popleft()

    def _sw_metrics(self) -> Dict[str, Any]:
        now = self._clock()
        self._sw_prune(now)
        total = len(self._events)
        failures = sum(1 for _, ok in self._events if not ok)
        return {"samples": total, "failures": failures,
                "failure_rate": round(failures / total, 4) if total else 0.0,
                "window_sec": self.window_sec, "state": self.state}

    def _sw_allow(self) -> bool:
        now = self._clock()
        self._sw_prune(now)
        if self.state == "CLOSED":
            return True
        if self.state == "OPEN":
            if self.opened_at is not None and \
                    (now - self.opened_at) >= self.recovery_timeout_sec:
                self.probes = 0
                self._sw_transition("HALF_OPEN", "滑动窗口恢复期到期，进入半开")
                return True
            return False
        if self.probes < self.half_open_max_probes:
            self.probes += 1
            return True
        return False

    def _sw_record_success(self) -> None:
        now = self._clock()
        self._events.append((now, True))
        if self.state == "HALF_OPEN":
            self.probes = 0
            self._sw_transition("CLOSED", "半开探测成功，恢复闭合")

    def _sw_record_failure(self) -> None:
        now = self._clock()
        self._events.append((now, False))
        if self.state == "HALF_OPEN":
            self.opened_at = now
            self._sw_transition("OPEN", "半开探测失败，重新打开")
            return
        self._sw_prune(now)
        total = len(self._events)
        failures = sum(1 for _, ok in self._events if not ok)
        rate = failures / total if total else 0.0
        if self.state == "CLOSED" and total >= self.min_samples \
                and rate >= self.failure_rate_threshold:
            self.opened_at = now
            self._sw_transition(
                "OPEN", f"窗口失败率 {rate:.2%} ≥ 阈值 "
                        f"{self.failure_rate_threshold:.0%}（样本 {total}）")

    # ------------------------------------------------------------------ #
    # 通用 Trace/Span 遥测（r05：Span 上下文 + 健康汇总）
    # ------------------------------------------------------------------ #
    def _tracer_init(self, log_path: str) -> None:
        self.log_path = os.path.abspath(log_path)
        self._trace_id = uuid.uuid4().hex[:16]
        self._span_stack: List[str] = []
        self._lock = threading.Lock()

    @staticmethod
    def _span_digest(action: str, payload: Any) -> str:
        canonical = json.dumps({"action": action, "payload": payload},
                               ensure_ascii=False, sort_keys=True, default=str)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]

    def _span_append(self, record: Dict[str, Any]) -> None:
        directory = os.path.dirname(self.log_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        line = json.dumps(record, ensure_ascii=False, default=str)
        with self._lock:
            with open(self.log_path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")

    @contextlib.contextmanager
    def _span_ctx(self, action: str,
                  payload: Optional[Dict[str, Any]] = None
                  ) -> Iterator[Dict[str, Any]]:
        parent_span_id = self._span_stack[-1] if self._span_stack else None
        span_id = uuid.uuid4().hex[:16]
        record: Dict[str, Any] = {
            "trace_id": self._trace_id,
            "span_id": span_id,
            "parent_span_id": parent_span_id,
            "action": action,
            "timestamp": datetime.datetime.now().isoformat(timespec="milliseconds"),
            "duration_ms": 0.0,
            "status": "SUCCESS",
            "sha256_16": self._span_digest(action, payload),
            "details": {"payload": payload},
        }
        started = time.perf_counter()
        self._span_stack.append(span_id)
        try:
            yield record
        except BaseException as exc:
            record["duration_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
            record["status"] = "FAILED"
            record["details"] = dict(record.get("details") or {})
            record["details"]["error"] = f"{type(exc).__name__}: {exc}"
            self._span_append(record)
            raise
        else:
            record["duration_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
            record["status"] = "SUCCESS"
            self._span_append(record)
        finally:
            if self._span_stack and self._span_stack[-1] == span_id:
                self._span_stack.pop()
            elif span_id in self._span_stack:
                self._span_stack.remove(span_id)

    def _jsonl_health(self) -> Dict[str, Any]:
        total = success = failed = 0
        last_span_at: Optional[str] = None
        if not os.path.exists(self.log_path):
            return {"total": 0, "success": 0, "failed": 0,
                    "success_rate": 0.0, "last_span_at": None}
        with open(self.log_path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(record, dict):
                    continue
                total += 1
                if str(record.get("status", "")).upper() == "SUCCESS":
                    success += 1
                else:
                    failed += 1
                last_span_at = record.get("timestamp") or last_span_at
        return {
            "total": total,
            "success": success,
            "failed": failed,
            "success_rate": round(success / total, 4) if total else 0.0,
            "last_span_at": last_span_at,
        }

    # ------------------------------------------------------------------ #
    # 执行策略：r15 / r16 的 “结果信封 + 熔断 + 退避”
    # ------------------------------------------------------------------ #
    def _execute_envelope(self, action_name: str, callable_fn: Callable[[], Any],
                          max_retries: int = 3,
                          base_backoff_sec: float = 0.05) -> Dict[str, Any]:
        if not self.breaker.can_execute():
            self.tracer.trace(action_name, 0.0, "CIRCUIT_BROKEN",
                              error="熔断器处于 OPEN 状态，拦截快速失败")
            raise RuntimeError(
                f"看门狗拦截：目标服务熔断器处于 [{self.breaker.state}] 状态，请等待冷却恢复！")

        start_time = time.time()
        last_exception = None
        for attempt in range(1, max_retries + 1):
            try:
                result = callable_fn()
                duration_ms = (time.time() - start_time) * 1000.0
                self.breaker.record_success()
                self.tracer.trace(action_name, duration_ms, "SUCCESS",
                                  payload={"attempt": attempt})
                return {"ok": True, "result": result, "attempts": attempt,
                        "duration_ms": duration_ms}
            except Exception as e:
                last_exception = e
                self.breaker.record_failure()
                if attempt < max_retries:
                    jitter = random.uniform(0.01, 0.05)
                    backoff = (base_backoff_sec * (2 ** (attempt - 1))) + jitter
                    time.sleep(backoff)

        duration_ms = (time.time() - start_time) * 1000.0
        self.tracer.trace(action_name, duration_ms, "FAILED",
                          error=str(last_exception))
        return {"ok": False, "error": str(last_exception), "attempts": max_retries,
                "duration_ms": duration_ms}

    def _probe_envelope(self) -> Dict[str, Any]:
        test_rec = self.tracer.trace("probe_health", 1.2, "HEALTHY",
                                     payload={"check": "l10"})
        return {
            "status": "healthy",
            "layer": "L10",
            "circuit_state": self.breaker.state,
            "log_path": self.tracer.log_path,
            "sample_trace_id": test_rec["trace_id"],
        }

    # ------------------------------------------------------------------ #
    # 执行策略：r18 的 “熔断快照 + 超时看门狗 + 结果报告”
    # ------------------------------------------------------------------ #
    def _record_row(self, **fields: Any) -> Dict[str, Any]:
        row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime()),
               "circuit_state": self.breaker.state}
        row.update(fields)
        return self._append_jsonl(self.telemetry_path, row)

    def _execute_circuit_report(self, fn: Callable[[], Any], retries: int = 3,
                                base_delay: float = 0.01, max_delay: float = 0.2,
                                rng: Optional[random.Random] = None,
                                name: str = "task") -> Dict[str, Any]:
        rng = rng or random.Random(20261110)
        trace_id = uuid.uuid4().hex[:16]
        attempts = 0
        last_error = ""
        for attempt in range(1, max(1, retries) + 1):
            attempts = attempt
            span_id = uuid.uuid4().hex[:8]
            if not self.breaker.allow():
                self._record_row(trace_id=trace_id, span_id=span_id, name=name,
                                 attempt=attempt, status="CIRCUIT_OPEN",
                                 duration_ms=0, sha256=self._digest(last_error),
                                 error=last_error, backoff_ms=0)
                return {"ok": False, "status": "CIRCUIT_OPEN", "attempts": attempts,
                        "trace_id": trace_id, "error": last_error,
                        "circuit": self.breaker.snapshot()}
            t0 = time.monotonic()
            try:
                result = fn()
                duration_ms = int((time.monotonic() - t0) * 1000)
                self.breaker.record_success()
                self._record_row(trace_id=trace_id, span_id=span_id, name=name,
                                 attempt=attempt, status="OK",
                                 duration_ms=duration_ms,
                                 sha256=self._digest(result), error="",
                                 backoff_ms=0)
                return {"ok": True, "status": "OK", "attempts": attempts,
                        "result": result, "trace_id": trace_id,
                        "duration_ms": duration_ms,
                        "circuit": self.breaker.snapshot()}
            except Exception as exc:  # noqa: BLE001 - 容灾层必须接住并留痕
                last_error = f"{type(exc).__name__}: {exc}"
                duration_ms = int((time.monotonic() - t0) * 1000)
                self.breaker.record_failure()
                backoff_ms = 0
                if attempt < retries:
                    ceiling = min(max_delay, base_delay * (2 ** (attempt - 1)))
                    backoff_ms = int(rng.uniform(0, ceiling) * 1000)
                self._record_row(trace_id=trace_id, span_id=span_id, name=name,
                                 attempt=attempt, status="FAILED",
                                 duration_ms=duration_ms,
                                 sha256=self._digest(last_error),
                                 error=last_error, backoff_ms=backoff_ms)
                if backoff_ms:
                    time.sleep(backoff_ms / 1000.0)
        return {"ok": False, "status": "FAILED", "attempts": attempts,
                "trace_id": trace_id, "error": last_error,
                "circuit": self.breaker.snapshot()}

    def _watchdog_run(self, fn: Callable[[], Any], timeout_s: float = 0.1,
                      name: str = "watchdog") -> Dict[str, Any]:
        trace_id = uuid.uuid4().hex[:16]
        span_id = uuid.uuid4().hex[:8]
        box: Dict[str, Any] = {}

        def runner() -> None:
            t0 = time.monotonic()
            try:
                box["result"] = fn()
                box["duration_ms"] = int((time.monotonic() - t0) * 1000)
            except Exception as exc:  # noqa: BLE001
                box["error"] = f"{type(exc).__name__}: {exc}"

        thread = threading.Thread(target=runner, name=name, daemon=True)
        t0 = time.monotonic()
        thread.start()
        thread.join(max(0.0, float(timeout_s)))
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        if thread.is_alive():
            self._record_row(trace_id=trace_id, span_id=span_id, name=name,
                             attempt=1, status="TIMEOUT", duration_ms=elapsed_ms,
                             sha256=self._digest(timeout_s),
                             error=f"timeout>{timeout_s}s", backoff_ms=0)
            return {"ok": False, "status": "TIMEOUT", "trace_id": trace_id,
                    "timeout_s": timeout_s, "duration_ms": elapsed_ms}
        if "error" in box:
            self._record_row(trace_id=trace_id, span_id=span_id, name=name,
                             attempt=1, status="FAILED", duration_ms=elapsed_ms,
                             sha256=self._digest(box["error"]),
                             error=box["error"], backoff_ms=0)
            return {"ok": False, "status": "FAILED", "trace_id": trace_id,
                    "error": box["error"], "duration_ms": elapsed_ms}
        self._record_row(trace_id=trace_id, span_id=span_id, name=name,
                         attempt=1, status="OK", duration_ms=elapsed_ms,
                         sha256=self._digest(box.get("result")), error="",
                         backoff_ms=0)
        return {"ok": True, "status": "OK", "result": box.get("result"),
                "trace_id": trace_id, "duration_ms": elapsed_ms}

    # ------------------------------------------------------------------ #
    # 执行策略：r19 的 “trace 序列 + 熔断 + 全抖动退避”
    # ------------------------------------------------------------------ #
    def _execute_trace_report(self, name: str, fn: Callable[[], Any],
                              max_attempts: int = 3, base_delay: float = 0.01,
                              cap: float = 0.2,
                              rng: Optional[random.Random] = None,
                              breaker: Any = None) -> Dict[str, Any]:
        br = breaker or self.breaker
        trace_id = uuid.uuid4().hex
        attempts = 0
        last_error = ""
        trace: List[Dict[str, Any]] = []
        for attempt in range(1, max(1, int(max_attempts)) + 1):
            if not br.can_execute():
                trace.append({"attempt": attempt, "status": "CIRCUIT_OPEN"})
                return {"ok": False, "attempts": attempts, "trace_id": trace_id,
                        "error": "circuit_open", "breaker_state": br.state,
                        "trace": trace, "engine": self.ENGINE}
            attempts = attempt
            span_id = uuid.uuid4().hex
            t0 = time.monotonic()
            try:
                result = fn()
                dur = (time.monotonic() - t0) * 1000
                self.tracer.log(trace_id, span_id, name, dur, "OK", attempt,
                                self._sha_str(result))
                br.record_success()
                trace.append({"attempt": attempt, "status": "OK",
                              "duration_ms": round(dur, 3)})
                return {"ok": True, "attempts": attempts, "result": result,
                        "trace_id": trace_id, "breaker_state": br.state,
                        "trace": trace, "engine": self.ENGINE}
            except Exception as exc:  # noqa: BLE001 - 这里是容灾边界，必须兜住
                last_error = f"{type(exc).__name__}: {exc}"
                dur = (time.monotonic() - t0) * 1000
                self.tracer.log(trace_id, span_id, name, dur, "ERROR", attempt,
                                self._sha_str(last_error), last_error)
                br.record_failure()
                trace.append({"attempt": attempt, "status": "ERROR",
                              "error": last_error, "duration_ms": round(dur, 3)})
                if attempt < max_attempts:
                    time.sleep(self.backoff_delay(attempt, base_delay, cap, rng))
        return {"ok": False, "attempts": attempts, "trace_id": trace_id,
                "error": last_error, "breaker_state": br.state,
                "trace": trace, "engine": self.ENGINE,
                "next": "重试耗尽，交由上游降级或人工介入（不静默吞异常）"}


    # ------------------------------------------------------------------ #
    # 遥测后处理：分位 / 聚合 / Trace 重建（r19 Cycle 2）
    # ------------------------------------------------------------------ #
    @staticmethod
    def _percentile(values: List[float], pct: float) -> float:
        if not values:
            return 0.0
        ordered = sorted(values)
        if len(ordered) == 1:
            return round(ordered[0], 3)
        idx = (len(ordered) - 1) * pct
        lo, hi = int(idx), min(len(ordered) - 1, int(idx) + 1)
        frac = idx - lo
        return round(ordered[lo] * (1 - frac) + ordered[hi] * frac, 3)

    def _aggregate_telemetry(self, rows: Optional[List[Dict[str, Any]]] = None,
                             n: int = 200) -> Dict[str, Any]:
        rows = rows if rows is not None else self.read_telemetry(n)
        groups: Dict[str, List[Dict[str, Any]]] = {}
        for rec in rows:
            groups.setdefault(str(rec.get("name", "unknown")), []).append(rec)
        by_name: Dict[str, Dict[str, Any]] = {}
        for name, items in groups.items():
            durations = [float(r.get("duration_ms", 0) or 0) for r in items]
            errors = sum(1 for r in items if str(r.get("status", "")).upper() != "OK")
            by_name[name] = {
                "count": len(items), "errors": errors,
                "error_rate": round(errors / len(items), 4) if items else 0.0,
                "p50": self._percentile(durations, 0.50),
                "p95": self._percentile(durations, 0.95),
                "p99": self._percentile(durations, 0.99),
                "max": round(max(durations), 3) if durations else 0.0,
            }
        all_durations = [float(r.get("duration_ms", 0) or 0) for r in rows]
        all_errors = sum(1 for r in rows if str(r.get("status", "")).upper() != "OK")
        return {"ok": True, "total_spans": len(rows), "span_names": sorted(by_name),
                "by_name": by_name,
                "overall": {"error_rate": round(all_errors / len(rows), 4) if rows else 0.0,
                            "p50": self._percentile(all_durations, 0.50),
                            "p95": self._percentile(all_durations, 0.95),
                            "p99": self._percentile(all_durations, 0.99)},
                "window_rows": n}

    def _reconstruct_traces(self, rows: Optional[List[Dict[str, Any]]] = None,
                            n: int = 200) -> Dict[str, Any]:
        rows = rows if rows is not None else self.read_telemetry(n)
        traces: Dict[str, List[Dict[str, Any]]] = {}
        for rec in rows:
            traces.setdefault(str(rec.get("trace_id", "unknown")), []).append(rec)
        built = []
        for trace_id, spans in traces.items():
            spans = sorted(spans, key=lambda r: str(r.get("ts", "")))
            total = round(sum(float(s.get("duration_ms", 0) or 0) for s in spans), 3)
            errors = [s for s in spans if str(s.get("status", "")).upper() != "OK"]
            built.append({"trace_id": trace_id, "span_count": len(spans),
                          "total_duration_ms": total,
                          "attempts": sum(int(s.get("attempt", 1) or 1) for s in spans),
                          "error_count": len(errors),
                          "complete": bool(spans),
                          "span_sequence": [s.get("name") for s in spans],
                          "status": "OK" if not errors else "DEGRADED"})
        built.sort(key=lambda t: (-t["total_duration_ms"], t["trace_id"]))
        return {"ok": bool(built), "trace_count": len(built),
                "traces": built[:50],
                "slowest": built[0]["trace_id"] if built else None}


# 角色兼容别名：不保留整份副本，只保留名字。
ContentTelemetryWatchdog = TelemetryWatchdog
GrowthTelemetryWatchdog = TelemetryWatchdog
