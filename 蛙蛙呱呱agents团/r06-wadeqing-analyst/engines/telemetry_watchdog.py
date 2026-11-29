# -*- coding: utf-8 -*-
"""r06 薄适配器 → shared.engines.telemetry_watchdog.TelemetryCore。

L10 工业容灾层：看门狗熔断（滑窗失败率 + 半开连续成功）、指数退避重试、
超时强熔断与全链路 Span 遥测。保留原类名与分析域特有的 W3C traceparent 追踪。
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import random
import threading
import time
import uuid
from typing import Any, Callable, Dict, Generator, List, Optional, Tuple, Type

from shared.engines.telemetry_watchdog import TelemetryCore


class TimeoutException(RuntimeError):
    """任务执行超时异常。"""
    pass


class AnalysisWatchdogBreaker(TelemetryCore):
    """看门狗与熔断器，防止耗时分析或死锁阻塞系统，对标 Resilience4j 与 Temporal Activity Watchdog。"""

    TIMEOUT_EXC = TimeoutException

    def __init__(
        self,
        failure_threshold: int = 3,
        reset_timeout_sec: float = 5.0,
        half_open_success_threshold: int = 2,
        window_size: int = 10,
        failure_ratio_threshold: float = 0.5,
        min_calls_in_window: int = 2,
    ):
        self._cbw_init(failure_threshold, reset_timeout_sec,
                       half_open_success_threshold, window_size,
                       failure_ratio_threshold, min_calls_in_window)

    window_stats = TelemetryCore._cbw_window_stats
    get_state = TelemetryCore._cbw_get_state
    execute_with_guard = TelemetryCore._cbw_execute_guard
    retry_with_backoff = TelemetryCore._cbw_retry_with_backoff
    reset = TelemetryCore._cbw_reset
    run_isolated = TelemetryCore._cbw_run_isolated
    execute_with_budget = TelemetryCore._cbw_execute_with_budget


class AnalysisTelemetryTracer(TelemetryCore):
    """工业级遥测追踪器，输出结构化 OpenTelemetry 规范兼容的 telemetry.jsonl 日志。"""

    def __init__(self, log_path: str = None, latency_alert_threshold_ms: float = 100.0,
                 sample_rate: float = 1.0):
        if not log_path:
            log_path = self._role_default_path(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.log_path = log_path
        self.latency_alert_threshold_ms = latency_alert_threshold_ms
        self.sample_rate = max(0.0, min(1.0, float(sample_rate)))
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ #
    # W3C traceparent
    # ------------------------------------------------------------------ #
    @staticmethod
    def new_traceparent(trace_id: Optional[str] = None,
                        span_id: Optional[str] = None) -> str:
        """生成 W3C Trace Context 标准 traceparent 头。"""
        trace = (trace_id or uuid.uuid4().hex).ljust(32, "0")[:32]
        span = (span_id or uuid.uuid4().hex[:16]).ljust(16, "0")[:16]
        return f"00-{trace}-{span}-01"

    @staticmethod
    def parse_traceparent(header: str) -> Dict[str, str]:
        """解析 traceparent；非法格式抛出 ValueError。"""
        parts = (header or "").split("-")
        if len(parts) != 4 or len(parts[1]) != 32 or len(parts[2]) != 16:
            raise ValueError(f"Invalid traceparent: {header}")
        return {"version": parts[0], "trace_id": parts[1],
                "parent_span_id": parts[2], "flags": parts[3]}

    def record_span(
        self,
        action_name: str,
        duration_ms: float,
        status: str,
        details: Dict[str, Any] = None,
        trace_id: str = None,
        parent_span_id: str = None,
        traceparent: str = None,
    ) -> Dict[str, Any]:
        """记录单一 Span 追踪日志，自动计算 Payload SHA256，并在耗时过长时注入离群告警。"""
        details = details or {}
        if traceparent:
            try:
                ctx = self.parse_traceparent(traceparent)
                trace_id = trace_id or ctx["trace_id"]
                parent_span_id = parent_span_id or ctx["parent_span_id"]
            except ValueError:
                pass
        trace_id = (trace_id or uuid.uuid4().hex).ljust(32, "0")[:32]
        span_id = uuid.uuid4().hex[:16]
        active_traceparent = f"00-{trace_id}-{span_id}-01"

        try:
            payload_str = json.dumps(details, sort_keys=True, ensure_ascii=False)
        except Exception:
            payload_str = str(details)
        sha256_hash = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()[:12]

        is_outlier = duration_ms >= self.latency_alert_threshold_ms
        alert = "LATENCY_OUTLIER" if is_outlier else None
        sampled = self.sample_rate >= 1.0 or random.random() < self.sample_rate

        record = {
            "trace_id": trace_id,
            "span_id": span_id,
            "parent_span_id": parent_span_id,
            "traceparent": active_traceparent,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime()),
            "action": action_name,
            "duration_ms": round(duration_ms, 3),
            "status": status,
            "payload_sha256": sha256_hash,
            "latency_alert": alert,
            "sampled": sampled,
            "details": details,
        }

        if sampled:
            with self._lock:
                with open(self.log_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")

        return record

    @contextlib.contextmanager
    def start_span(
        self,
        action_name: str,
        details: Dict[str, Any] = None,
        trace_id: str = None,
        parent_span_id: str = None,
        traceparent: str = None,
    ) -> Generator[Dict[str, Any], None, None]:
        """上下文管理器方式自动追踪执行耗时并记录 Span。"""
        details = details or {}
        active_trace = trace_id or uuid.uuid4().hex
        active_span = uuid.uuid4().hex[:16]
        active_traceparent = self.new_traceparent(active_trace, active_span)
        context_data = {
            "trace_id": active_trace,
            "span_id": active_span,
            "parent_span_id": parent_span_id,
            "traceparent": traceparent or active_traceparent,
            "details": details,
        }

        t0 = time.perf_counter()
        status = "SUCCESS"
        try:
            yield context_data
        except Exception as exc:
            status = "FAILED"
            details["error"] = str(exc)
            raise exc
        finally:
            cost_ms = (time.perf_counter() - t0) * 1000
            self.record_span(
                action_name=action_name,
                duration_ms=cost_ms,
                status=status,
                details=details,
                trace_id=active_trace,
                parent_span_id=parent_span_id,
                traceparent=traceparent,
            )

    def aggregate_metrics(self) -> Dict[str, Any]:
        """聚合遥测日志：调用量、失败率与 p50/p95/p99 延迟分位。"""
        spans = self.get_recent_spans(limit=100000)
        durations = sorted(float(s.get("duration_ms", 0.0)) for s in spans)
        failed = sum(1 for s in spans if s.get("status") == "FAILED")
        outliers = sum(1 for s in spans if s.get("latency_alert"))

        def _pct(q: float) -> float:
            if not durations:
                return 0.0
            idx = min(len(durations) - 1, max(0, int(round((len(durations) - 1) * q))))
            return round(durations[idx], 3)

        return {
            "span_count": len(spans),
            "failed": failed,
            "error_rate": round(failed / len(spans), 4) if spans else 0.0,
            "latency_outliers": outliers,
            "p50_ms": _pct(0.50),
            "p95_ms": _pct(0.95),
            "p99_ms": _pct(0.99),
            "sample_rate": self.sample_rate,
        }

    def get_recent_spans(self, limit: int = 10) -> List[Dict[str, Any]]:
        """获取最近落盘的 Span 记录。"""
        if not os.path.exists(self.log_path):
            return []
        spans = []
        with self._lock:
            with open(self.log_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            spans.append(json.loads(line))
                        except Exception:
                            pass
        return spans[-limit:]
