# -*- coding: utf-8 -*-
"""core/cards/execution —— 执行可验证层（P0）。

解决的问题（2026-11-29 大人糖复盘）：
    发卡带 nonce + 签名，但 `dispatch.by` 是执行者自报的自由文本；
    R01 自己写完四张卡，collect 照样收。nonce 只防「事后改卡」，
    不防「一开始就代写」。

本模块把执行侧证据拆成三件可校验的工件：
    1. execution_policy.yaml   项目级执行策略（warn / strict）
    2. dispatch_token.json     发卡时签发的派活凭证（绑定 card_id/nonce/questions）
    3. run_trace.json          执行者交回的运行轨迹（agent_id/model/steps）

strict 模式下，collect 要求三件齐；缺一件整卡拒收。
warn 模式保留旧项目兼容，只在产物上记 `execution_warnings`。

设计边界：
    - 本模块不做 LLM 调用，也不判断「这个 agent 是否真的思考过」；
      它只证明「有一份与卡绑定的执行记录，且执行者不是编排器自己」。
    - 密钥沿用 core.cards.pipeline 的 dispatch_key，避免第二套密钥。
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCHEMA_POLICY = "dsh.execution_policy/v1"
SCHEMA_TOKEN = "dsh.dispatch_token/v1"
SCHEMA_TRACE = "dsh.run_trace/v1"

#: 与 pipeline.SELF_WORKERS 保持一致：这些 id 视为「编排器自己写的」
SELF_WORKERS = {"r01", "solo", "solo_agent", "guagua", "orchestrator", "auto"}

DEFAULT_POLICY: Dict[str, Any] = {
    "schema": SCHEMA_POLICY,
    "mode": "warn",
    "require_probe": False,
    "require_review": False,
    "require_token": False,
    "require_trace": False,
    "coverage_floor": 0.5,
}

_POLICY_FILE = "execution_policy.yaml"


def policy_path(project: Path | str) -> Path:
    return Path(project) / _POLICY_FILE


def _read_yaml(p: Path) -> Dict[str, Any]:
    if not p.is_file():
        return {}
    try:
        import yaml
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        return raw if isinstance(raw, dict) else {}
    except Exception:  # noqa: BLE001
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            return raw if isinstance(raw, dict) else {}
        except Exception:  # noqa: BLE001
            return {}


def load_policy(project: Path | str) -> Dict[str, Any]:
    """读项目执行策略；缺文件时返回 warn（兼容老项目）。"""
    raw = _read_yaml(policy_path(project))
    out = dict(DEFAULT_POLICY)
    out.update({k: v for k, v in raw.items() if v is not None})
    if str(out.get("mode") or "") not in ("warn", "strict", "off"):
        out["mode"] = "warn"
    return out


def is_strict(project: Path | str) -> bool:
    return str(load_policy(project).get("mode") or "") == "strict"


def ensure_strict(project: Path | str) -> Dict[str, Any]:
    """新项目确认发卡时写 strict；已有策略不覆盖。"""
    p = policy_path(project)
    if p.is_file():
        return load_policy(project)
    policy = dict(DEFAULT_POLICY)
    policy.update({"mode": "strict", "require_probe": True,
                   "require_review": True, "require_token": True,
                   "require_trace": True, "coverage_floor": 0.5,
                   "written_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S")})
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        import yaml
        p.write_text(yaml.safe_dump(policy, allow_unicode=True, sort_keys=False),
                     encoding="utf-8")
    except Exception:  # noqa: BLE001
        p.write_text(json.dumps(policy, ensure_ascii=False, indent=2), encoding="utf-8")
    return policy


# --------------------------------------------------------------------------- #
# 派活凭证
# --------------------------------------------------------------------------- #
def _key() -> bytes:
    # 延迟导入，避免 core.cards.pipeline <-> execution 的循环导入
    from core.cards import pipeline as _pipeline
    return _pipeline._key()


def _canon(payload: Dict[str, Any]) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def _sign(payload: Dict[str, Any]) -> str:
    return hmac.new(_key(), _canon(payload), hashlib.sha256).hexdigest()


def token_path(project: Path | str, role: str) -> Path:
    return Path(project) / "cards" / role / "dispatch_token.json"


def issue_token(project: Path | str, role: str, nonce: str,
                questions: List[str], agent_id: str = "") -> Dict[str, Any]:
    """签发一张卡的派活凭证；返回落盘的 token。"""
    payload = {
        "card_id": role,
        "role": role,
        "nonce": nonce,
        "questions": list(questions),
        "issued_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "agent_id": str(agent_id or ""),
    }
    sig = _sign(payload)
    token = {"schema": SCHEMA_TOKEN, **payload,
             "token_id": hashlib.sha256(sig.encode("utf-8")).hexdigest()[:16],
             "sig": sig}
    p = token_path(project, role)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(token, ensure_ascii=False, indent=2), encoding="utf-8")
    return token


def verify_token(project: Path | str, role: str,
                 issued_rec: Dict[str, Any] | None) -> Tuple[bool, str]:
    """校验这张卡的派活凭证与 issued.json 是否同源、未被改动。"""
    rec = issued_rec or {}
    p = token_path(project, role)
    if not p.is_file():
        return False, f"{role}: 缺 dispatch_token.json（未走派活凭证）"
    try:
        token = json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, f"{role}: dispatch_token.json 解析失败（{exc}）"
    if str(token.get("schema")) != SCHEMA_TOKEN:
        return False, f"{role}: dispatch_token schema 不符"
    if str(token.get("role") or "") != role or str(token.get("card_id") or "") != role:
        return False, f"{role}: dispatch_token 角色不符"
    if str(token.get("nonce") or "") != str(rec.get("nonce") or ""):
        return False, f"{role}: dispatch_token nonce 与 issued 不一致"
    if list(token.get("questions") or []) != list(rec.get("questions") or []):
        return False, f"{role}: dispatch_token 问句与 issued 不一致"
    payload = {k: token.get(k) for k in ("card_id", "role", "nonce", "questions",
                                         "issued_at", "agent_id")}
    if not hmac.compare_digest(str(token.get("sig") or ""), _sign(payload)):
        return False, f"{role}: dispatch_token 签名不匹配（凭证被改过）"
    return True, ""


# --------------------------------------------------------------------------- #
# 运行轨迹
# --------------------------------------------------------------------------- #
def trace_path(project: Path | str, role: str) -> Path:
    return Path(project) / "cards" / role / "run_trace.json"


def trace_template(role: str) -> Dict[str, Any]:
    return {
        "schema": SCHEMA_TRACE,
        "role": role,
        "agent_id": "",
        "model": "",
        "started_at": "",
        "ended_at": "",
        "steps": [{"tool": "", "query": "", "url": "", "at": ""}],
        "claims_sha": "",
    }


def verify_trace(project: Path | str, role: str,
                 producer_id: str = "") -> Tuple[bool, str]:
    """校验执行轨迹：有 agent、有步骤、执行者不是编排器。"""
    p = trace_path(project, role)
    if not p.is_file():
        return False, f"{role}: 缺 run_trace.json（没有执行轨迹）"
    try:
        tr = json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, f"{role}: run_trace.json 解析失败（{exc}）"
    if str(tr.get("schema")) != SCHEMA_TRACE:
        return False, f"{role}: run_trace schema 不符"
    if str(tr.get("role") or "") != role:
        return False, f"{role}: run_trace 角色不符"
    agent = str(tr.get("agent_id") or "").strip()
    if not agent:
        return False, f"{role}: run_trace 缺 agent_id"
    if agent.lower() in SELF_WORKERS:
        return False, f"{role}: 执行者是 {agent}（编排/作者自己），视为代写"
    if producer_id and agent != producer_id:
        return False, (f"{role}: run_trace.agent_id={agent} 与 "
                       f"claims.producer_id={producer_id} 不一致")
    steps = [s for s in (tr.get("steps") or []) if isinstance(s, dict)]
    if not steps:
        return False, f"{role}: run_trace 没有任何步骤"
    for i, s in enumerate(steps, 1):
        if not str(s.get("tool") or "").strip():
            return False, f"{role}: run_trace 第 {i} 步缺 tool"
        if not (str(s.get("query") or "").strip()
                or str(s.get("url") or "").strip()):
            return False, f"{role}: run_trace 第 {i} 步缺 query/url"
    return True, ""


# --------------------------------------------------------------------------- #
# 前置硬门（P1）
# --------------------------------------------------------------------------- #
def missing_prereqs(project: Path | str) -> List[str]:
    """strict 模式发卡前必须齐的三件：供给方案 / 探源目录 / 预检。"""
    root = Path(project)
    miss: List[str] = []
    if not (root / "supply.yaml").is_file() and not (root / "plan" / "supply.json").is_file():
        miss.append("supply.yaml 或 plan/supply.json（供给方案）")
    catalog = root / "cards" / "r18" / "data_catalog.json"
    if not catalog.is_file():
        miss.append("cards/r18/data_catalog.json（r18 探源目录）")
    else:
        try:
            doc = json.loads(catalog.read_text(encoding="utf-8-sig"))
            if not (doc.get("sources") or doc.get("tables") or doc.get("datasets")
                    or doc.get("catalog")):
                miss.append("data_catalog.json 为空（没有任何源）")
        except Exception:  # noqa: BLE001
            miss.append("data_catalog.json 解析失败")
    pf = root / "plan" / "preflight.json"
    if not pf.is_file():
        miss.append("plan/preflight.json（P1–P9 预检）")
    else:
        try:
            doc = json.loads(pf.read_text(encoding="utf-8-sig"))
            if not doc.get("ok"):
                miss.append("preflight 未通过")
        except Exception:  # noqa: BLE001
            miss.append("preflight.json 解析失败")
    return miss
