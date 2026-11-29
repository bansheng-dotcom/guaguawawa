# -*- coding: utf-8 -*-
"""r18 薄适配器 → shared.engines.telemetry_watchdog.TelemetryCore。

L10 工业容灾层 —— 三态熔断 + 指数退避全抖动 + 全链路遥测。
保留原类名 CircuitBreaker / DataEngTelemetryWatchdog 与 telemetry 行字段。
"""
from __future__ import annotations

import json
import os
from core.base.workspace import role_workspace  # noqa: E402

import random
import time
from typing import Any, Callable, Dict, List, Optional

from shared.engines.telemetry_watchdog import TelemetryCore


class CircuitBreaker(TelemetryCore):
    """三态熔断器：CLOSED →（连续失败达阈值）OPEN →（恢复窗口到）HALF_OPEN。"""

    STATE_FIELD = "state"
    FAILURE_FIELD = "failures"
    OPENED_FIELD = "opened_at"
    OPENED_INIT = None
    THRESHOLD_ATTR = "failure_threshold"
    RECOVERY_ATTR = "recovery_timeout"
    CLOCK = staticmethod(time.monotonic)
    OPENED_ON_FAILURE = False
    RECOVERY_INCLUSIVE = True
    FAIL_ON_HALF_OPEN = True
    SUCCESS_MODE = "always"
    SUCCESS_TRANSITION = "always"
    SUCCESS_CLEAR_OPENED = True

    def __init__(self, failure_threshold: int = 3, recovery_timeout: float = 0.2,
                 name: str = "default", clock: Callable[[], float] = time.monotonic):
        self.failure_threshold = max(1, int(failure_threshold))
        self.recovery_timeout = max(0.0, float(recovery_timeout))
        self.name = name
        self.clock = clock
        self._cb_reset_state()

    allow = TelemetryCore._cb_allow
    record_success = TelemetryCore._cb_record_success
    record_failure = TelemetryCore._cb_record_failure

    def snapshot(self) -> Dict[str, Any]:
        return {"name": self.name, "state": self.state, "failures": self.failures,
                "threshold": self.failure_threshold,
                "recovery_timeout_s": self.recovery_timeout}


class DataEngTelemetryWatchdog(TelemetryCore):
    """L10 工业容灾看门狗。"""

    def __init__(self, workspace_dir: Optional[str] = None,
                 breaker: Optional[CircuitBreaker] = None,
                 telemetry_name: str = "telemetry.jsonl"):
        here = os.path.dirname(os.path.abspath(__file__))
        self.workspace_dir = workspace_dir or os.path.join(
            role_workspace(os.path.dirname(here)))
        os.makedirs(self.workspace_dir, exist_ok=True)
        self.telemetry_path = os.path.join(self.workspace_dir, telemetry_name)
        self.breaker = breaker or CircuitBreaker()

    # ------------------------------------------------------------------ #
    # 遥测
    # ------------------------------------------------------------------ #
    _record = TelemetryCore._record_row
    _digest = staticmethod(TelemetryCore._digest)

    def read_telemetry(self, limit: int = 200) -> List[Dict[str, Any]]:
        return self._read_jsonl(self.telemetry_path, limit)

    # ------------------------------------------------------------------ #
    # 重试 + 退避 + 熔断 / 超时看门狗
    # ------------------------------------------------------------------ #
    execute_with_resilience = TelemetryCore._execute_circuit_report
    watchdog = TelemetryCore._watchdog_run

    # ------------------------------------------------------------------ #
    # 健康汇总
    # ------------------------------------------------------------------ #
    def health(self) -> Dict[str, Any]:
        rows = self.read_telemetry()
        counts: Dict[str, int] = {}
        for row in rows:
            counts[row.get("status", "?")] = counts.get(row.get("status", "?"), 0) + 1
        return {"ok": True, "telemetry_path": self.telemetry_path,
                "records": len(rows), "counts": counts,
                "circuit": self.breaker.snapshot()}


# --------------------------------------------------------------------------- #
# CLI：python -m engines.telemetry_watchdog --probe --out ...
# --------------------------------------------------------------------------- #
def _cli(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="R18 L10 工业容灾看门狗")
    ap.add_argument("--probe", action="store_true", help="跑熔断/重试/超时探针")
    ap.add_argument("--out", default="", help="探针结果 JSON")
    args = ap.parse_args(argv)

    retry_wd = DataEngTelemetryWatchdog(
        breaker=CircuitBreaker(failure_threshold=5, recovery_timeout=0.01),
        telemetry_name="telemetry.jsonl")
    state = {"n": 0}

    def flaky() -> str:
        state["n"] += 1
        if state["n"] < 3:
            raise RuntimeError(f"upstream jitter #{state['n']}")
        return "pipeline_ok"

    retry = retry_wd.execute_with_resilience(flaky, retries=3, base_delay=0.001,
                                             name="flaky")

    wd = DataEngTelemetryWatchdog(breaker=CircuitBreaker(failure_threshold=2,
                                                         recovery_timeout=0.01))

    def hard_fail() -> str:
        raise TimeoutError("upstream timeout")

    failed = wd.execute_with_resilience(hard_fail, retries=2, base_delay=0.001,
                                        name="hard")
    rejected = wd.execute_with_resilience(hard_fail, retries=1, name="rejected")

    slow = wd.watchdog(lambda: (time.sleep(0.15), "late")[1], timeout_s=0.02, name="slow")
    fast = wd.watchdog(lambda: 42, timeout_s=0.2, name="fast")

    out = {
        "ok": bool(retry["ok"] and not failed["ok"] and not rejected["ok"]
                   and slow["status"] == "TIMEOUT" and fast["ok"]),
        "retry": {k: retry.get(k) for k in ("ok", "status", "attempts", "trace_id")},
        "hard_failure": {k: failed.get(k) for k in ("ok", "status", "attempts")},
        "circuit_open": {k: rejected.get(k) for k in ("ok", "status")},
        "watchdog_timeout": {k: slow.get(k) for k in ("ok", "status", "timeout_s")},
        "watchdog_ok": {k: fast.get(k) for k in ("ok", "status", "result")},
        "health": wd.health(),
    }
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
    print("__AGENT_RESULT__ " + json.dumps(
        {"ok": out["ok"], "retry": out["retry"], "timeout": out["watchdog_timeout"]["status"],
         "records": out["health"]["records"], "telemetry": out["health"]["telemetry_path"]},
        ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(_cli())
