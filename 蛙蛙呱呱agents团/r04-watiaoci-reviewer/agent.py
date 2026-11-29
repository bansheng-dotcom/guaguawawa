# -*- coding: utf-8 -*-
"""R04 蛙挑刺（独立评审官）——薄调度器。

子命令：
  manifest / demo / run --task <id> / contract / review / case / harness
  + 7 个技能子命令（artifact/gate/criteria/quality/facts/strengths/human）

设计约定（对齐 r02/r03/r07）：
- 技能只做确定性计算，无 LLM 调用；退出码：ok=true → 0，否则 1。
- run --task 走 agents/core/base/workspace.py 协议（runlog 写 ../workspace/runlog.jsonl）。
- R04 边界：只评已存在成品、不参与生产、只记录不修复。
"""
from __future__ import annotations

# --- 运行时引导（META-001 Stage 3）：agents/ 所在根入 sys.path ---
import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_AGENTS_ROOT = _os.path.dirname(_HERE)
_WORKSPACE_ROOT = _os.path.dirname(_AGENTS_ROOT)
for _p in (_AGENTS_ROOT, _WORKSPACE_ROOT, _HERE):
    if _p not in _sys.path:
        _sys.path.insert(0, _p)



import argparse
import json
import os
import sys
from shared.chat_cli import add_chat_parser, handle_chat
from typing import Any, Dict, List, Optional, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)          # agents/
for _p in (_ROOT, _HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from skills import SKILLS, SKILL_BY_NAME                          # noqa: E402
from skills import _common as c                                    # noqa: E402
from skills import s08_blind_audit as blind_audit                   # noqa: E402
import contracts                                                    # noqa: E402
import cases as cases_lib                                           # noqa: E402
import review as review_lib                                        # noqa: E402
import harness as harness_lib                                       # noqa: E402

from core.base import protocol, workspace                 # noqa: E402
from core.prompt_kernel import add_clarify_parser, clarify_cli, fallback_route  # noqa: E402
from shared import role_runtime  # REP-001 报告引擎
from shared.skill_contract import enrich  # noqa: E402

ws = workspace.Workspace(os.path.join(_ROOT, "workspace"))

ROLE = "r04"
DIRS = os.path.basename(_HERE)

# ---------------------------------------------------------------------------
# 意图路由（R07 踩坑：具体关键词靠前；大小写不敏感；命中即返回）
# 元组：(关键词组, skill, action, extra_args 默认值)
# ---------------------------------------------------------------------------
def _load_intent_routes():
    """意图路由唯一出处：prompt_profile.json 的 intent_routes（勿在代码里再写一份）。"""
    import json as _json
    _here = os.path.dirname(os.path.abspath(__file__))
    _p = os.path.join(_here, "prompt_profile.json")
    try:
        with open(_p, encoding="utf-8") as _f:
            _data = _json.load(_f)
    except (OSError, ValueError):
        return []
    def _defaults(d):
        out = {}
        for k, v in (d or {}).items():
            if isinstance(v, dict) and "__path__" in v:
                out[k] = os.path.join(_here, *str(v["__path__"]).split("/"))
            else:
                out[k] = v
        return out
    return [(tuple(r.get("when") or []), str(r.get("skill") or ""),
             str(r.get("action") or ""), _defaults(r.get("defaults")))
            for r in (_data.get("intent_routes") or [])]


_INTENT_ROUTES = _load_intent_routes()
_DEFAULT_ROUTE: Tuple[str, str, Dict[str, str]] = ("criteria", "review", {})


def route_intent(intent: str) -> Tuple[str, str, Dict[str, str]]:
    low = str(intent or "").lower()
    # 最长关键词优先：避免通用词（如「评审」）遮蔽专用词（如「人工评审」）
    best = None
    for keys, skill, action, extra in _INTENT_ROUTES:
        for k in keys:
            kl = k.lower()
            if kl in low and (best is None or len(kl) > best[0]):
                best = (len(kl), skill, action, extra)
    if best is not None:
        return best[1], best[2], best[3]
    # 关键词未命中：交给共享 L02 内核；不再静默落到 criteria.review。
    return fallback_route(ROLE, intent)


# ---------------------------------------------------------------------------
# CLI 组装
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="agent.py", description="R04 蛙挑刺（独立评审官）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("manifest", help="打印角色能力清单")
    sub.add_parser("demo", help="用真实示例跑一组代表性动作")

    rp = sub.add_parser("run", help="按 task 卡执行一次评审任务")
    rp.add_argument("--task", required=True, help="task id（workspace 协议）")
    add_clarify_parser(sub)

    cp = sub.add_parser("contract", help="技能契约登记表")
    csub = cp.add_subparsers(dest="ccmd", required=True)
    csub.add_parser("list", help="列出全部 skill/action")
    cvp = csub.add_parser("validate", help="校验输出是否符合契约")
    cvp.add_argument("--skill", required=True, choices=contracts.skill_names())
    cvp.add_argument("--action", required=True)
    cvp.add_argument("--output", required=True, help="result.json 路径")

    rvp = sub.add_parser("review", help="对抗评审（T7）：对评审产出本身再评审")
    rvp.add_argument("--packet", required=True, help="产出包 JSON（{skill,action,result}）")
    rvp.add_argument("--judge", action="store_true",
                     help="追加独立盲审并写 r04_signoff.json（默认不开启，输出不变）")
    rvp.add_argument("--signoff-out", default="r04_signoff.json",
                     help="--judge 的签发结果路径（默认 r04_signoff.json）")

    cap = sub.add_parser("case", help="案例库")
    cap.add_argument("case_id", nargs="?", default=None,
                     help="缺省=列出全部；给定 id=展示并校验")

    hp = sub.add_parser("harness", help="确定性验证器")
    hsub = hp.add_subparsers(dest="hcmd", required=True)
    hmp = hsub.add_parser("materials", help="材料门禁（BLOCKED 判定）")
    hmp.add_argument("--input", required=True)
    hvp = hsub.add_parser("verdict", help="评审产出结构门禁")
    hvp.add_argument("--input", required=True)
    hpp = hsub.add_parser("plan", help="分析计划门禁")
    hpp.add_argument("--input", required=True)
    hrp = hsub.add_parser("runlog", help="最近 n 条 runlog")
    hrp.add_argument("--n", type=int, default=5)

    for m in SKILLS:
        m.add_parser(sub)
    # 盲审技能只有 1 个动作，不并入 SKILLS（角色级技能要求 ≥2 动作），单独挂 CLI。
    blind_audit.add_parser(sub)
    return ap


# ---------------------------------------------------------------------------
# manifest / demo
# ---------------------------------------------------------------------------
def make_manifest() -> Dict[str, Any]:
    # blind_audit 只有 1 个动作，不并入 SKILLS（角色级技能要求 ≥2 动作），
    # 但它必须可被发现，所以单独并入 manifest 的技能清单。
    all_skills = list(SKILLS) + [blind_audit]
    skills = [{"name": m.NAME, "skill": m.NAME, "desc": m.DESC, "description": m.DESC,
               "actions": [{"action": a, "help": h}
                           for a, h in m.ACTIONS.items()]}
              for m in all_skills]
    from core.base import registry
    role = registry.by_id(ROLE)
    return enrich({
        "role": role["id"],
        "dirs": DIRS,
        "name": "蛙挑刺（独立评审官）",
        "title": role["title"],
        "capabilities": role["capabilities"],
        "inputs": role["inputs"],
        "outputs": role["outputs"],
        "capability_status": {"default": "real", "reason": "本地确定性评审可执行", "external_actions": "simulated"},
        "desc": "对已存在成品做独立评审：三级证据链、硬门禁复核、外置判据、质量批评、"
                "事实核查、保留优点复评、人工评审工作流。只记录不修复。",
        "skills": skills,
        "skill_count": len(SKILLS),
        "action_count": sum(len(m.ACTIONS) for m in SKILLS),
        "cases": [r["case_id"] for r in cases_lib.list_cases()],
        "contracts": [f"{s}/{a}" for s in contracts.skill_names()
                      for a in contracts.actions(s)],
        "boundary": {
            "in_scope": ["评已存在成品", "记录 FAIL 与证据", "出 pass/warn/fail 三态"],
            "out_of_scope": ["生产新成品", "修复产品（归 R08/R09）", "替生产方决定"],
            "never": ["评审者==生产者（身份红线）", "评审只记录不修复",
                      "完成声明无证据即 FAIL"],
        },
        "intent_routes": [{"keys": list(k), "skill": s, "action": a}
                          for k, s, a, _ in _INTENT_ROUTES],
    }, all_skills)


def _run_demo() -> int:
    demo_specs = [
        ("criteria", "review", os.path.join(_HERE, "examples", "criteria_review.json"), {}),
        ("quality", "critique", os.path.join(_HERE, "examples", "quality_critique.json"), {}),
        ("gate", "audit", os.path.join(_HERE, "examples", "gate_audit.json"), {}),
    ]
    artifacts_dir = ws.artifact("r04-demo")
    os.makedirs(artifacts_dir, exist_ok=True)
    lines: List[str] = []
    ok_all = True
    for skill, action, path, extra in demo_specs:
        args = argparse.Namespace(cmd=skill, action=action, input=path, **extra)
        out = SKILL_BY_NAME[skill].run(args)
        ok_all = ok_all and bool(out.get("ok"))
        c.write_json(os.path.join(artifacts_dir, f"{skill}-{action}.json"), out)
        verdict = out.get("verdict") or out.get("overall") or ("ok" if out.get("ok") else "FAIL")
        lines.append(f"[demo] {skill} {action} → verdict={verdict} ok={out.get('ok')}")
    lines.append(f"[demo] 产物目录：{artifacts_dir}")
    print("__AGENT_RESULT__ " + json.dumps({
        "ok": ok_all, "verdict": "PASS" if ok_all else "FAIL",
        "checks": [{"ok": ok_all, "dim": "demo", "msg": "r04 demo 技能链路"}],
        "note": "r04 demo 真实运行汇总"}, ensure_ascii=False))
    print("\n".join(lines))
    return 0 if ok_all else 1


# ---------------------------------------------------------------------------
# run --task（workspace 协议）
# ---------------------------------------------------------------------------
def _first_input_file(inputs) -> Optional[str]:
    for p in inputs or []:
        s = getattr(p, "name", "")
        if s and os.path.isfile(str(s)):
            return str(s)
    return None


def _mkns(**kw) -> argparse.Namespace:
    return argparse.Namespace(**kw)


def run_task(task_id: str) -> int:
    task = ws.read_task(task_id)
    if task is None:
        print(f"[run] task 不存在：{task_id}", file=sys.stderr)
        return 1
    if task.owner != ROLE:
        print(f"[run] task.owner={task.owner!r} != r04：拒绝执行（越权）",
              file=sys.stderr)
        return 1

    ws.set_status(task_id, "running")
    ws.emit(protocol.Event.now(ROLE, "task_started", task_id))

    intent = str(task.intent or "")
    skill, action, extra = route_intent(intent)
    if skill == "__clarify__":
        ws.set_status(task_id, "failed")
        ws.emit(protocol.Event.now(ROLE, "task_failed", task_id,
                                   {"reason": "needs_clarification",
                                    "questions": extra.get("questions", [])}))
        print(json.dumps({"error": "needs_clarification",
                          "questions": extra.get("questions", []),
                          "assumptions": extra.get("assumptions", []),
                          "plan": extra.get("plan")}, ensure_ascii=False))
        return 2
    input_path = _first_input_file(task.inputs) or extra.get("input") or ""
    if not input_path or not os.path.isfile(input_path):
        ws.set_status(task_id, "failed")
        ws.emit(protocol.Event.now(ROLE, "task_failed", task_id,
                                   {"reason": "缺少输入文件"}))
        print("[run] 缺少输入文件", file=sys.stderr)
        return 1

    mod = SKILL_BY_NAME[skill]
    args = _mkns(action=action, input=input_path,
                 **{k: v for k, v in extra.items() if k != "input"})
    out = mod.run(args)
    ok = bool(out.get("ok"))

    out_dir = ws.artifact(f"run-{task_id}")
    os.makedirs(out_dir, exist_ok=True)
    result_path = os.path.join(out_dir, f"{skill}_{action}_result.json")
    c.write_json(result_path, out)
    ports = role_runtime.emit(
        role=ROLE, name="蛙挑刺", title="独立评审官", result=out,
        skill=skill, action=action, intent=intent, out_dir=out_dir, input_path=input_path,
        md_name="review_report")

    ws.update_task(task_id, {"outputs": [
        protocol.Port(f"run-{task_id}/{skill}_{action}_result.json", "data",
                      "application/json").to_dict(),
        *[protocol.Port(f"run-{task_id}/{p.name}", p.kind, p.media_type).to_dict()
          for p in ports],
    ], "status": "done" if ok else "failed"})
    ws.emit(protocol.Event.now(ROLE, "task_finished", task_id,
                               {"skill": skill, "action": action, "ok": ok}))
    ws.log_run(ROLE, {"skill": f"{skill}/{action}", "task_id": task_id,
                      "ok": ok, "verdict": out.get("verdict")})
    print(f"[run] task={task_id} 路由 {skill}/{action} → {'ok' if ok else 'FAIL'}")
    c.emit(out)
    return 0 if ok else 1


# ---------------------------------------------------------------------------
# review --judge：规则评审 + 独立盲审 → 签发文件
# ---------------------------------------------------------------------------
def _review_signoff(packet: Dict[str, Any], rules_out: Dict[str, Any]) -> Dict[str, Any]:
    """盲审只看正文本身：从产出包 result 里取正文，取不到则序列化 result。"""
    draft_obj = packet.get("result") if isinstance(packet.get("result"), dict) else packet
    text = blind_audit.extract_text(draft_obj)
    if not text.strip():
        text = json.dumps(draft_obj, ensure_ascii=False, sort_keys=True)
    judge = blind_audit.audit_text(text)
    return {
        "schema": "r04_signoff.v1",
        "rules": rules_out,
        "judge": {
            "findings": judge["findings"],
            "by_code": judge["by_code"],
            "verdict": judge["verdict"],
            "judge_request": judge["judge_request"],
        },
    }


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main(argv: Optional[List[str]] = None) -> int:
    _meta = role_runtime.handle_meta_command(list(sys.argv[1:] if argv is None else argv), ROLE)
    if _meta is not None:
        return _meta

    args = build_parser().parse_args(argv)
    cmd = args.cmd
    if cmd == "manifest":
        c.emit(make_manifest())
        return 0
    if cmd == "demo":
        return _run_demo()
    if cmd == "run":
        return run_task(args.task)
    if cmd == "clarify":
        return clarify_cli(ROLE, args.intent)
    if cmd == "contract":
        if args.ccmd == "list":
            rows = [f"{s}/{a}" for s in contracts.skill_names()
                    for a in contracts.actions(s)]
            print(json.dumps(rows, ensure_ascii=False, indent=2))
            return 0
        data = json.load(open(args.output, encoding="utf-8"))
        v = contracts.validate_output(args.skill, args.action, data)
        print(json.dumps(v, ensure_ascii=False, indent=2))
        return 0 if v["ok"] else 1
    if cmd == "review":
        packet = json.load(open(args.packet, encoding="utf-8"))
        out = review_lib.review_packet(packet)
        if not args.judge:
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 0 if out["ok"] else 1
        signoff = _review_signoff(packet, out)
        c.write_json(args.signoff_out, signoff)
        print(json.dumps(signoff, ensure_ascii=False, indent=2))
        ok = bool(out.get("ok")) and signoff["judge"]["verdict"] != "BLOCK"
        return 0 if ok else 1
    if cmd == "case":
        if not args.case_id:
            print(json.dumps(cases_lib.list_cases(), ensure_ascii=False, indent=2))
            return 0
        try:
            case = cases_lib.load_case(args.case_id)
        except KeyError as exc:
            print(f"[case] {exc}", file=sys.stderr)
            return 1
        v = cases_lib.validate_case(args.case_id)
        print(json.dumps({"case": {k: case.get(k) for k in
                                   ("case_id", "display_name", "description",
                                    "default_question")},
                          "validate": v}, ensure_ascii=False, indent=2))
        return 0 if v["ok"] else 1
    if cmd == "harness":
        try:
            out = (harness_lib.validate_runlog(args.n) if args.hcmd == "runlog"
                   else harness_lib.run_validator(args.hcmd, args.input))
        except FileNotFoundError as e:
            out = {"ok": False, "error": f"input not found: {e.filename or e}"}
        except (KeyError, ValueError, TypeError) as e:
            out = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out.get("ok") else 1
    if cmd == "blind_audit":
        try:
            out = blind_audit.run(args)
        except FileNotFoundError as e:
            out = {"ok": False, "checks": [],
                   "error": f"input not found: {e.filename or e}"}
        except (KeyError, ValueError, TypeError) as e:
            out = {"ok": False, "checks": [], "error": f"{type(e).__name__}: {e}"}
        c.emit(out)
        ws.log_run(ROLE, {"skill": f"blind_audit/{args.action}",
                          "ok": bool(out.get("ok")),
                          "verdict": out.get("verdict")})
        return 0 if out.get("ok") else 1
    m = SKILL_BY_NAME.get(cmd)
    if m is None:
        print(f"未知命令：{cmd}", file=sys.stderr)
        return 2
    try:
        out = m.run(args)
    except FileNotFoundError as e:
        out = {"ok": False, "checks": [],
               "error": f"input not found: {e.filename or e}"}
    except (KeyError, ValueError, TypeError) as e:
        out = {"ok": False, "checks": [], "error": f"{type(e).__name__}: {e}"}
    c.emit(out)
    ws.log_run(ROLE, {"skill": f"{m.NAME}/{args.action}", "ok": bool(out.get("ok")),
                      "verdict": out.get("verdict")})
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
