# -*- coding: utf-8 -*-
"""执行可验证层（P0–P4）回归。

对应升级方案：
    P0 派活凭证 / run_trace / producer
    P1 前置硬门（在 pipeline.issue 中判）
    P2 R03/R04 独立复核
    P3 waiver
    P4 覆盖率标签
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

TEAM = Path(__file__).resolve().parent.parent
if str(TEAM) not in sys.path:
    sys.path.insert(0, str(TEAM))

from core.cards import execution, pipeline as dispatch
from core.review import review_r03, review_r04


def _claims(nonce: str, producer: str = "dsh-subagent-r06") -> dict:
    return {
        "schema": "dsh.agent.claims/v1",
        "contract": "v4",
        "card_spec": False,
        "role": "r06",
        "producer_id": producer,
        "dispatch": {"nonce": nonce, "role": "r06", "by": producer,
                     "questions": ["Q1"]},
        "meta": {"title": "执行层测试", "intent": "执行层测试", "profile": "research"},
        "numbers": [{"id": "N1", "name": "市场规模", "value": 12, "unit": "亿元",
                     "entity": "全国", "period": "2025", "measure_id": "market_size",
                     "grain_id": "G_region_year", "caliber": "测试",
                     "value_from": "source", "source_file": "S1", "grade": "B"}],
        "sources": [{"file": "S1", "kind": "web", "title": "测试来源",
                     "org": "测试机构", "url": "https://example.com/a",
                     "date": "2026-01-01", "grade": "B",
                     "quote": "这是一条足够长的原文引文用于字段校验"}],
        "sections": [{
            "title": "规模12亿元",
            "question": "规模多少",
            "answers": ["Q1"],
            "refs": ["N1"],
            "boundary": "测试口径，仅用于回归",
            "reading": [
                {"strong": "事实　", "text": "规模 12 亿元", "refs": ["N1"]},
                {"strong": "机理　", "text": "测试机理", "refs": ["N1"]},
                {"strong": "反例　", "text": "若跌破 10 亿元则作废", "refs": ["N1"]},
            ],
            "falsifier": "若跌破 10 亿元，本节作废",
        }],
        "boundaries": ["测试口径"],
        "explore": [],
        "unanswered": [],
        "conflicts": [],
    }


def _project(tmp: Path, with_trace: bool = True) -> Path:
    base = tmp / "proj"
    base.mkdir()
    (base / "clarify.json").write_text(json.dumps({
        "status": "confirmed", "intent": "执行层测试",
        "asks": [{"id": "Q1", "text": "规模多少", "must": True}],
    }, ensure_ascii=False), encoding="utf-8")
    (base / "execution_policy.yaml").write_text(
        "mode: strict\nrequire_token: true\nrequire_trace: true\n",
        encoding="utf-8")
    nonce = "abc12345"
    qids = ["Q1"]
    token = execution.issue_token(base, "r06", nonce, qids)
    sig = dispatch.sign("r06", nonce, qids)
    (base / "coverage").mkdir()
    (base / "coverage" / "issued.json").write_text(json.dumps({
        "schema": "dsh.report.issued/v1",
        "cards": {"r06": {"nonce": nonce, "sig": sig, "questions": qids,
                          "token_id": token["token_id"],
                          "execution_policy": "strict"}},
    }, ensure_ascii=False), encoding="utf-8")
    (base / "cards" / "r06").mkdir(parents=True, exist_ok=True)
    (base / "cards" / "r06" / "TASK.md").write_text("# 工单 r06\n", encoding="utf-8")
    (base / "cards" / "r06" / "claims.json").write_text(
        json.dumps(_claims(nonce), ensure_ascii=False), encoding="utf-8")
    if with_trace:
        (base / "cards" / "r06" / "run_trace.json").write_text(json.dumps({
            "schema": "dsh.run_trace/v1", "role": "r06",
            "agent_id": "dsh-subagent-r06", "model": "test",
            "steps": [{"tool": "WebSearch", "query": "市场规模",
                       "at": "2026-11-29T10:00:00"}],
        }, ensure_ascii=False), encoding="utf-8")
    return base


def test_token_roundtrip_and_tamper():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        tok = execution.issue_token(base, "r06", "n1", ["Q1"])
        rec = {"nonce": "n1", "questions": ["Q1"], "token_id": tok["token_id"]}
        ok, why = execution.verify_token(base, "r06", rec)
        assert ok, why
        p = execution.token_path(base, "r06")
        doc = json.loads(p.read_text(encoding="utf-8"))
        doc["nonce"] = "n2"
        p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        ok2, why2 = execution.verify_token(base, "r06", rec)
        assert not ok2 and "nonce" in why2


def test_trace_rejects_missing_and_self_worker():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "cards" / "r06").mkdir(parents=True, exist_ok=True)
        ok, why = execution.verify_trace(base, "r06", "dsh-subagent-r06")
        assert not ok and "run_trace" in why
        (base / "cards" / "r06" / "run_trace.json").write_text(json.dumps({
            "schema": "dsh.run_trace/v1", "role": "r06", "agent_id": "r01",
            "steps": [{"tool": "WebSearch", "query": "x"}],
        }, ensure_ascii=False), encoding="utf-8")
        ok2, why2 = execution.verify_trace(base, "r06", "r01")
        assert not ok2 and "代写" in why2


def test_missing_prereqs_lists_three_items():
    with tempfile.TemporaryDirectory() as tmp:
        miss = execution.missing_prereqs(Path(tmp))
        assert len(miss) == 3, miss


def test_missing_prereqs_accepts_r18_catalog():
    """r18 的真实落点是 cards/r18/data_catalog.json，键是 catalog。"""
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "plan").mkdir()
        (base / "plan" / "supply.json").write_text("{}", encoding="utf-8")
        (base / "plan" / "preflight.json").write_text(
            json.dumps({"ok": True}), encoding="utf-8")
        (base / "cards" / "r18").mkdir(parents=True)
        (base / "cards" / "r18" / "data_catalog.json").write_text(
            json.dumps({"catalog": [{"table": "t"}]}, ensure_ascii=False),
            encoding="utf-8")
        assert execution.missing_prereqs(base) == []


def test_preflight_writes_plan_preflight_json():
    """preflight 必须落盘，否则 strict 永远缺入场券（发不出卡）。"""
    import argparse
    from core.report import report_cli

    with tempfile.TemporaryDirectory() as tmp:
        ns = argparse.Namespace(dir=tmp, min_sources=0)
        assert report_cli.cmd_preflight(ns) == 1     # 空项目必然不过
        doc = json.loads((Path(tmp) / "plan" / "preflight.json")
                         .read_text(encoding="utf-8"))
        assert doc["ok"] is False and doc["checks"]


def test_strict_issue_refuses_without_prereqs():
    """P1 验收：缺 supply/catalog/preflight 就不发 nonce。"""
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "plan.json").write_text(json.dumps({"status": "confirmed",
                                                   "cards": []}), encoding="utf-8")
        (base / "clarify.json").write_text(json.dumps({
            "status": "confirmed", "intent": "前置门测试",
            "asks": [{"id": "Q1", "text": "规模多少", "must": True}],
        }, ensure_ascii=False), encoding="utf-8")
        (base / "execution_policy.yaml").write_text("mode: strict\n", encoding="utf-8")
        res = dispatch.issue(str(base))
        assert res["ok"] is False and res["stage"] == "prereq", res
        assert len(res["missing"]) == 3
        assert not (base / "coverage" / "issued.json").exists()


def test_strict_collect_requires_run_trace():
    with tempfile.TemporaryDirectory() as tmp:
        base = _project(Path(tmp), with_trace=False)
        _, problems = dispatch.collect(str(base), min_sources=0,
                                       waiver_reason="回归测试")
        assert any("run_trace" in p for p in problems), problems


def test_strict_collect_accepts_full_execution_and_reviews():
    with tempfile.TemporaryDirectory() as tmp:
        base = _project(Path(tmp), with_trace=True)
        merged, problems = dispatch.collect(str(base), min_sources=0,
                                            waiver_reason="回归测试")
        assert not [p for p in problems if "run_trace" in p or "dispatch_token" in p], problems
        assert merged["r04"]["ok"], merged["r04"]
        assert merged["r03"]["ok"], merged["r03"]
        assert merged["coverage_cells"]["total"] == 0
        assert merged["coverage_cells"]["rate"] == 0.0


def test_self_producer_is_rejected():
    with tempfile.TemporaryDirectory() as tmp:
        base = _project(Path(tmp), with_trace=True)
        p = base / "cards" / "r06" / "claims.json"
        doc = json.loads(p.read_text(encoding="utf-8"))
        doc["producer_id"] = "r01"
        p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        _, problems = dispatch.collect(str(base), min_sources=0,
                                       waiver_reason="回归测试")
        assert any("代写" in p for p in problems), problems


def test_r03_red_line_and_safe_context():
    bad = {"sections": [{"title": "x", "reading": [{"text": "下药"}]}]}
    assert not review_r03(bad)["ok"]
    safe = {"sections": [{"title": "x", "reading": [{"text": "本项目不涉及未成年人"}]}]}
    assert review_r03(safe)["ok"]


def test_r04_flags_missing_falsifier():
    claims = _claims("n")
    claims["sections"][0]["falsifier"] = ""
    res = review_r04(claims)
    assert not res["ok"]
    assert any("缺证伪" in x for x in res["failed"])


def test_collect_waiver_requires_reason_and_scope():
    """P3 验收：--allow-degraded 必须同时给 reason 与 scope。"""
    import argparse
    from core.report import report_cli

    ns = argparse.Namespace(dir="x", out="y", intent="", pdf=False,
                            allow_partial=False, min_sources=0,
                            verify_quotes=True, strict_quotes=True,
                            allow_degraded=True, waiver_reason="目标站点反爬",
                            waiver_scope="")
    assert report_cli.cmd_collect(ns) == 2


def test_run_line_blocks_render_when_r04_fails():
    """P2 验收：strict 项目 R04 不签 → 不渲染。"""
    import argparse
    from core.report import report_cli

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "execution_policy.yaml").write_text("mode: strict\n", encoding="utf-8")
        out = base / "out"
        out.mkdir()
        claims = _claims("n")
        claims["sections"][0]["falsifier"] = ""
        cp = out / "claims_merged.json"
        cp.write_text(json.dumps(claims, ensure_ascii=False), encoding="utf-8")
        ns = argparse.Namespace(claims=str(cp), source=None, layout="flow",
                                waiver_reason="", waiver_scope="")
        rc = report_cli.cmd_run_line(ns)
        assert rc == 2
        assert not (out / "report.html").exists()
        signoff = json.loads((base / "r04_signoff.json").read_text(encoding="utf-8"))
        assert signoff["ok"] is False
