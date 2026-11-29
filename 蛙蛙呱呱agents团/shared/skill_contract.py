# -*- coding: utf-8 -*-
"""shared.skill_contract —— 把技能模块翻译成「调用者可用的契约」。

为什么需要它
------------
调用者（宿主大模型）只看 manifest 就能发出一次正确调用，不该再去 `--help`
或读源码。这里从 argparse 自动抽取参数，避免手写 schema 与代码漂移。

两类入口
--------
build_manifest(skills, meta)  新角色直接用：给 meta，返回完整 manifest
enrich(manifest, skills)      老角色兼容：拿现有 manifest dict，补契约字段

三个可选声明（写了才有，缺了在 coverage 里体现）
    EXAMPLES  可直接复制的调用示例（不含 "python agent.py" 前缀）
    RETURNS   返回对象的键说明
    NOT_FOR   什么情况下不该调用本技能
"""
from __future__ import annotations

import argparse
from typing import Any, Dict, List

SCHEMA = "dsh.agent_manifest/v2"
SKIP_ACTIONS = (argparse._HelpAction, argparse._SubParsersAction)  # noqa: SLF001


def _type_name(action: argparse.Action) -> str:
    # store_true / store_false 的 action.type 是 None，按语义报 bool，不报 str
    if isinstance(action, (argparse._StoreTrueAction,  # noqa: SLF001
                           argparse._StoreFalseAction)):  # noqa: SLF001
        return "bool"
    if isinstance(action, argparse._CountAction):  # noqa: SLF001
        return "int"
    t = getattr(action, "type", None)
    if t in (int, float, str):
        return t.__name__
    nargs = getattr(action, "nargs", None)
    if nargs in ("+", "*") or (isinstance(nargs, int) and nargs > 1):
        return "list"
    return "str"


def _default(action: argparse.Action) -> Any:
    d = getattr(action, "default", None)
    if d is None or d is argparse.SUPPRESS or d == "":
        return None
    if isinstance(d, (int, float, str, bool, list)):
        return d
    return str(d)


def _params(parser: argparse.ArgumentParser) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for a in parser._actions:  # noqa: SLF001
        if isinstance(a, SKIP_ACTIONS) or not a.option_strings:
            continue
        row: Dict[str, Any] = {
            "flag": a.option_strings[0],
            "type": _type_name(a),
            "required": bool(getattr(a, "required", False)),
            "default": _default(a),
            "help": (a.help or "").strip(),
        }
        if getattr(a, "choices", None):
            row["choices"] = list(a.choices)
        out.append(row)
    return out


def _subparser(parser: argparse.ArgumentParser):
    for a in parser._actions:  # noqa: SLF001
        if isinstance(a, argparse._SubParsersAction):  # noqa: SLF001
            return a
    return None


def _actions(parser: argparse.ArgumentParser) -> List[Dict[str, Any]]:
    """展开动作：无子命令 → 单动作；有子命令 → 每个子命令一项（可再嵌套一层）。"""
    sub = _subparser(parser)
    if sub is None:
        return [{"action": None, "params": _params(parser)}]
    out: List[Dict[str, Any]] = []
    for name, child in sub.choices.items():
        row: Dict[str, Any] = {"action": name, "params": _params(child)}
        inner = _subparser(child)
        if inner is not None:
            row["actions"] = [{"action": n, "params": _params(p)}
                              for n, p in inner.choices.items()]
        out.append(row)
    return out


def describe(module) -> Dict[str, Any]:
    """一个技能模块 → 契约条目。单个模块出错不拖垮整份 manifest。"""
    base = {"name": str(getattr(module, "NAME", "")),
            "summary": str(getattr(module, "DESC", "") or "")}
    extras = {
        "examples": [str(x) for x in (getattr(module, "EXAMPLES", None) or [])],
        "returns": getattr(module, "RETURNS", None) or {},
        "not_for": [str(x) for x in (getattr(module, "NOT_FOR", None) or [])],
    }
    # 没有 add_parser 的模块（内置校验器）：只能报动作名，参数由适配层管
    if not hasattr(module, "add_parser"):
        actions = list((getattr(module, "ACTIONS", None) or {}).keys())
        return {**base, **extras, "interface": "internal",
                "actions": [{"action": a, "params": []} for a in actions]}
    try:
        top = argparse.ArgumentParser(add_help=False)
        sub = top.add_subparsers(dest="skill")
        module.add_parser(sub)
        parser = sub.choices[module.NAME]
    except Exception as exc:  # noqa: BLE001
        return {**base, **extras, "error": f"{type(exc).__name__}: {exc}"}
    return {**base, **extras, "interface": "cli", "actions": _actions(parser)}


def coverage(contracts: List[Dict[str, Any]]) -> Dict[str, int]:
    """契约完整度：调用者最缺哪一块，一眼可见。"""
    return {
        "skills": len(contracts),
        "params": sum(1 for c in contracts
                      if c.get("interface") == "cli" and c.get("actions")),
        "examples": sum(1 for c in contracts if c.get("examples")),
        "returns": sum(1 for c in contracts if c.get("returns")),
        "not_for": sum(1 for c in contracts if c.get("not_for")),
        "internal": sum(1 for c in contracts if c.get("interface") == "internal"),
        "errors": sum(1 for c in contracts if c.get("error")),
    }


def _contracts(skills) -> List[Dict[str, Any]]:
    return [describe(m) for m in skills or []]


def enrich(manifest: Dict[str, Any], skills) -> Dict[str, Any]:
    """给现有 manifest 补契约字段。原有键全部保留，不破坏老调用方。"""
    out = dict(manifest)
    contracts = _contracts(skills)
    out.setdefault("schema", SCHEMA)
    out["skill_contract"] = contracts
    out["contract_coverage"] = coverage(contracts)
    return out


def build_manifest(skills, meta: Dict[str, Any]) -> Dict[str, Any]:
    """新角色入口：meta 即原有 manifest 字段，自动补 schema 与契约。"""
    out = dict(meta)
    out.setdefault("skills", [(m.NAME, m.DESC) for m in skills])
    return enrich(out, skills)
