# -*- coding: utf-8 -*-
"""报告产线的「门禁」职责：把门禁结论固化进 manifest，而不是由执行者口头宣布。

2026-12-15 从 `core/report/report_flow.py`（1588 行）按职责拆出的第一块。
`report_flow` 保留同名门面转发（`run_flow_gate`），调用方无需改动。

纪律：
- 门禁脚本指纹（sha256）必须与 `configs/report_gate.lock.json` 一致，否则判 `G0_gate_lock`；
- 改门禁 = 改文件 + `scripts/check_gate_lock.py --write` + 单独提交，reviewer 在 diff 里看得到。
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[2]


def _gate_sha() -> str:
    p = ROOT / "scripts" / "check_report_flow.py"
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else ""


def _gate_lock() -> str:
    p = ROOT / "configs" / "report_gate.lock.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return str(d.get("check_report_flow.py") or "")
    except Exception:  # noqa: BLE001
        return ""


def run_flow_gate(html_path: str) -> Dict[str, Any]:
    """产线自己过门禁：结论进 manifest，不再由执行者口头宣布。"""
    from scripts.check_report_flow import check_html  # noqa: PLC0415
    r = check_html(html_path)
    sha, pinned = _gate_sha(), _gate_lock()
    violations = list(r.get("violations") or [])
    if pinned and sha and pinned != sha:
        violations.append({
            "id": "G0_gate_lock",
            "msg": "门禁脚本与 configs/report_gate.lock.json 不一致："
                   "改门禁必须单独提交并更新锁文件（scripts/check_gate_lock.py --write）"})
    return {"ok": (not violations), "verdict": "PASS" if not violations else "FAIL",
            "violations": violations, "stats": r.get("stats") or {},
            "depth": r.get("depth"), "gate_script": "scripts/check_report_flow.py",
            "gate_sha256": sha, "gate_pinned": (not pinned) or pinned == sha,
            "checked_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S")}
