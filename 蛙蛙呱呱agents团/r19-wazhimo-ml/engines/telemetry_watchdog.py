# -*- coding: utf-8 -*-
"""r19 薄适配器 → shared.engines.telemetry_watchdog.TelemetryCore。

L10 工业容灾层 —— 三态看门狗熔断 + 全抖动退避 + 全链路遥测。
保留原类名（WatchdogBreaker / SlidingWindowBreaker / TelemetryTracer /
R19TelemetryWatchdog）、模块常量与遥测字段，熔断/滑动窗口由共享内核承载。
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
from core.base.workspace import role_workspace  # noqa: E402

import random
import sys
import time
import uuid
from typing import Any, Callable, Dict, List, Optional

from shared.engines.telemetry_watchdog import TelemetryCore

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROLE = os.path.dirname(_HERE)
_AGENTS = os.path.dirname(_ROLE)
for _p in (_HERE, _ROLE, _AGENTS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

CLOSED, OPEN, HALF_OPEN = "CLOSED", "OPEN", "HALF_OPEN"


def _sha(obj: Any) -> str:
    raw = obj if isinstance(obj, (bytes, bytearray)) else str(obj).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class WatchdogBreaker(TelemetryCore):
    """三态熔断器：CLOSED → (失败达阈值) → OPEN → (恢复窗口到期) → HALF_OPEN。"""

    STATE_FIELD = "state"
    FAILURE_FIELD = "failures"
    OPENED_FIELD = "opened_at"
    OPENED_INIT = None
    THRESHOLD_ATTR = "failure_threshold"
    RECOVERY_ATTR = "recovery_timeout_sec"
    CLOCK = staticmethod(time.monotonic)
    OPENED_ON_FAILURE = False
    RECOVERY_INCLUSIVE = True
    FAIL_ON_HALF_OPEN = True
    SKIP_TRIP_IF_OPEN = True
    SUCCESS_MODE = "always"
    SUCCESS_TRANSITION = "always"
    SUCCESS_CLEAR_OPENED = True
    TRACE_TRANSITIONS = True
    TRANSITION_STYLE = "state_ts"

    def __init__(self, failure_threshold: int = 2, recovery_timeout_sec: float = 0.1,
                 clock: Optional[Callable[[], float]] = None):
        self.failure_threshold = max(1, int(failure_threshold))
        self.recovery_timeout_sec = float(recovery_timeout_sec)
        self._clock = clock or time.monotonic
        self._cb_reset_state()

    def _cb_reason(self, kind: str) -> str:
        if kind == "threshold":
            return f"连续失败 {self.failures} 次达阈值 {self.failure_threshold}"
        if kind == "half_open_fail":
            return "半开探测失败，重新打开"
        if kind == "half_open_entry":
            return "恢复窗口到期，放行半开探测"
        if kind == "success":
            return "探测成功，恢复闭合"
        return super()._cb_reason(kind)

    can_execute = TelemetryCore._cb_can_execute
    record_success = TelemetryCore._cb_record_success
    record_failure = TelemetryCore._cb_record_failure


class SlidingWindowBreaker(TelemetryCore):
    """[Cycle 2] 滑动窗口失败率熔断：按时间窗统计，而非连续计数。"""

    def __init__(self, window_sec: float = 60.0, failure_rate_threshold: float = 0.5,
                 min_samples: int = 5, recovery_timeout_sec: float = 1.0,
                 half_open_max_probes: int = 1,
                 clock: Optional[Callable[[], float]] = None):
        self._sw_init(window_sec, failure_rate_threshold, min_samples,
                      recovery_timeout_sec, half_open_max_probes, clock)

    metrics = TelemetryCore._sw_metrics
    can_execute = TelemetryCore._sw_allow
    record_success = TelemetryCore._sw_record_success
    record_failure = TelemetryCore._sw_record_failure


class TelemetryTracer(TelemetryCore):
    """把每次执行写成一行 JSONL 遥测。"""

    def __init__(self, log_path: str):
        self.log_path = log_path
        os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)

    def log(self, trace_id: str, span_id: str, name: str, duration_ms: float,
            status: str, attempt: int = 1, sha256: str = "",
            error: str = "") -> Dict[str, Any]:
        rec = {"ts": datetime.datetime.now().isoformat(timespec="milliseconds"),
               "trace_id": trace_id, "span_id": span_id, "name": name,
               "duration_ms": round(float(duration_ms), 3), "status": status,
               "attempt": int(attempt), "sha256": sha256, "error": error[:500]}
        return self._append_jsonl(self.log_path, rec)


class R19TelemetryWatchdog(TelemetryCore):
    """弹性执行器：熔断 + 全抖动退避重试 + 遥测。"""

    ENGINE = "R19TelemetryWatchdog"
    LAYER = "L10"
    CAPABILITIES = [
        "CLOSED/OPEN/HALF_OPEN 三态熔断器与恢复窗口",
        "指数退避 + Full Jitter 重试 (可注入 RNG，确定性可测)",
        "telemetry.jsonl 全链路遥测 (TraceID/SpanID/SHA256/耗时/状态)",
        "[C2] 滑动窗口失败率熔断 + 半开探测配额",
        "[C2] 遥测聚合 (p50/p95/p99、错误率、分 span 统计)",
        "[C2] Trace 重建 (按 trace_id 还原 span 序列与总耗时)",
    ]

    def __init__(self, workspace_dir: Optional[str] = None,
                 log_path: Optional[str] = None):
        ws = workspace_dir or os.path.join(role_workspace(_ROLE))
        self.log_path = log_path or os.path.join(ws, "telemetry.jsonl")
        self.tracer = TelemetryTracer(self.log_path)
        self.breaker = WatchdogBreaker()

    # ------------------------------------------------------------------ #
    def probe_health(self) -> Dict[str, Any]:
        trace_id = uuid.uuid4().hex
        t0 = time.monotonic()
        ok = True
        try:
            self.tracer.log(trace_id, uuid.uuid4().hex, "watchdog.probe",
                            (time.monotonic() - t0) * 1000, "OK", 1,
                            _sha({"layer": self.LAYER, "ts": trace_id}))
        except OSError as exc:  # pragma: no cover - 磁盘异常
            ok = False
            self.tracer_error = str(exc)
        return {"ok": ok, "engine": self.ENGINE, "layer": self.LAYER,
                "status": "healthy" if ok else "degraded",
                "log_path": self.log_path,
                "log_exists": os.path.exists(self.log_path),
                "breaker_state": self.breaker.state,
                "trace_id": trace_id,
                "capabilities": list(self.CAPABILITIES),
                "checks": [
                    {"ok": ok, "msg": "遥测写入成功", "dim": "L10.telemetry",
                     "sev": "OK" if ok else "CRITICAL"},
                    {"ok": self.breaker.state == CLOSED, "msg": "熔断器初始闭合",
                     "dim": "L10.breaker", "sev": "OK"},
                ],
                "timestamp": datetime.datetime.now().isoformat(timespec="seconds")}

    # ------------------------------------------------------------------ #
    @staticmethod
    def backoff_delay(attempt: int, base_delay: float = 0.05,
                      cap: float = 2.0, rng: Optional[random.Random] = None) -> float:
        """指数退避 + Full Jitter：delay ∈ [0, min(cap, base * 2^(attempt-1))]。"""
        r = rng or random
        ceil = min(cap, base_delay * (2 ** max(0, int(attempt) - 1)))
        return round(r.uniform(0, ceil), 6)

    execute_with_resilience = TelemetryCore._execute_trace_report

    # ------------------------------------------------------------------ #
    # [Cycle 2] 遥测聚合 + Trace 重建（共享内核实现）
    # ------------------------------------------------------------------ #
    _percentile = staticmethod(TelemetryCore._percentile)
    aggregate_telemetry = TelemetryCore._aggregate_telemetry

    def reconstruct_traces(self, rows: Optional[List[Dict[str, Any]]] = None,
                           n: int = 200) -> Dict[str, Any]:
        return self._reconstruct_traces(rows, n)

    def read_telemetry(self, n: int = 5) -> List[Dict[str, Any]]:
        return self._read_jsonl(self.log_path, n)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="R19 L10 看门狗熔断与遥测")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    wd = R19TelemetryWatchdog()
    out = wd.probe_health()
    ok_once = wd.execute_with_resilience("probe.healthcheck", lambda: {"status": "ok"},
                                         rng=random.Random(7))
    delays = [wd.backoff_delay(a, 0.05, 2.0, random.Random(7)) for a in range(1, 5)]
    out.update({"ok": bool(out["ok"] and ok_once["ok"]),
                "resilience_demo": {k: v for k, v in ok_once.items() if k != "result"},
                "backoff_delays": delays})
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps({"ok": out["ok"], "status": out["status"],
                      "log": out["log_path"], "delays": delays,
                      "out": args.out}, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
