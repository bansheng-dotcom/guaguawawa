#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""蛙蛙呱呱 · 20 角色统一入口（零第三方依赖）。

这个文件解决三个问题：
1. 不用记 20 个目录：`roles` / `info` 一眼看清谁负责什么。
2. 不用记每个角色的参数：`call <角色> <子命令> ...` 原样转发，
   角色支持什么，就能调用什么（包括 --help 和所有技能动作）。
3. 不用手工串流程：`plan` / `dispatch` / `status` 直接驱动 R01 编排器，
   `chat` 生成知识注入 Prompt，`check` 一次体检全部角色。

示例：
    python guagua.py roles
    python guagua.py info r06
    python guagua.py call r06 --help
    python guagua.py call r06 semantics validate --input examples/model.json
    python guagua.py chat --role r06 --intent "分析订单漏斗与留存"
    python guagua.py plan "停车场一年营收最大化"
    python guagua.py dispatch --all
    python guagua.py check
    python guagua.py audit --full
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

ROOT = Path(__file__).resolve().parent
PYTHON = sys.executable

# 让 core.base.registry 可导入；同时保持脚本可从任意目录启动。
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.base.registry import ROLES, by_id  # noqa: E402


# ---------------------------------------------------------------------------
# 基础工具
# ---------------------------------------------------------------------------

def _display_width(text: str) -> int:
    """粗略计算终端显示宽度：中文/全角按 2 列。"""
    return sum(2 if ord(ch) > 127 else 1 for ch in text)


def _pad(text: str, width: int) -> str:
    return text + " " * max(0, width - _display_width(text))


def _print_table(headers: Sequence[str], rows: Iterable[Sequence[str]]) -> None:
    rows = [list(row) for row in rows]
    widths = [_display_width(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], _display_width(str(cell)))
    line = "  ".join(_pad(str(h), widths[i]) for i, h in enumerate(headers))
    print(line)
    print("  ".join("-" * w for w in widths))
    for row in rows:
        print("  ".join(_pad(str(cell), widths[i]) for i, cell in enumerate(row)))


def _env() -> Dict[str, str]:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    # 兼容直接执行子目录 agent.py 时的 import core。
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    return env


def _run(cmd: Sequence[str], cwd: Path) -> int:
    """同步执行并继承 stdout/stderr，返回退出码。"""
    try:
        proc = subprocess.run([str(c) for c in cmd], cwd=str(cwd), env=_env())
        return int(proc.returncode)
    except FileNotFoundError as exc:
        print(f"[guagua] 找不到命令: {exc}", file=sys.stderr)
        return 127
    except KeyboardInterrupt:
        print("\n[guagua] 已中断", file=sys.stderr)
        return 130


def _run_capture(cmd: Sequence[str], cwd: Path, timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(c) for c in cmd],
        cwd=str(cwd),
        env=_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


# ---------------------------------------------------------------------------
# 角色解析
# ---------------------------------------------------------------------------

def resolve_role(token: str) -> Dict[str, Any]:
    """支持 r06 / 06 / 蛙得清 / r06-wadeqing-analyst / 数据分析师。"""
    raw = (token or "").strip()
    low = raw.lower()
    if not raw:
        raise SystemExit("[guagua] 角色不能为空，先运行: python guagua.py roles")

    candidates: List[Dict[str, Any]] = []
    for role in ROLES:
        values = {
            role["id"].lower(),
            role["name"].lower(),
            role["title"].lower(),
            role["dir"].lower(),
            role["id"][1:].lower(),
        }
        if low in values:
            candidates.append(role)
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        ids = "、".join(r["id"] for r in candidates)
        raise SystemExit(f"[guagua] 角色“{raw}”有歧义：{ids}；请改用角色 ID。")

    # 允许模糊匹配中文名 / 目录名 / 标题。
    fuzzy = [r for r in ROLES if low in r["name"].lower() or low in r["dir"].lower() or low in r["title"].lower()]
    if len(fuzzy) == 1:
        return fuzzy[0]
    ids = "、".join(r["id"] for r in (fuzzy or ROLES))
    raise SystemExit(f"[guagua] 未找到角色“{raw}”。可选：{ids}")


def _role_agent(role: Dict[str, Any]) -> Path:
    return ROOT / role["dir"] / "agent.py"


def _require_agent(role: Dict[str, Any]) -> Path:
    agent = _role_agent(role)
    if not agent.exists():
        raise SystemExit(f"[guagua] 角色文件不存在: {agent}")
    return agent


# ---------------------------------------------------------------------------
# 子命令
# ---------------------------------------------------------------------------

def cmd_roles(_: argparse.Namespace) -> int:
    rows = []
    for r in ROLES:
        rows.append([
            r["id"],
            r["name"],
            r["title"],
            r["status"],
            " + ".join(r["inputs"]),
            " + ".join(r["outputs"]),
            "、".join(r["capabilities"][:3]) + ("…" if len(r["capabilities"]) > 3 else ""),
        ])
    print("蛙蛙呱呱 · 20 角色总览\n")
    _print_table(["ID", "代号", "职位", "状态", "输入", "输出", "能力（前 3 项）"], rows)
    print("\n查看详情: python guagua.py info r06")
    print("调用角色: python guagua.py call r06 --help")
    return 0


def cmd_info(args: argparse.Namespace) -> int:
    role = resolve_role(args.role)
    print(f"{role['id']} · {role['name']}｜{role['title']}")
    print("=" * 72)
    print(f"目录    : {role['dir']}")
    print(f"状态    : {role['status']}")
    print(f"输入端口: {', '.join(role['inputs'])}")
    print(f"输出端口: {', '.join(role['outputs'])}")
    print("\n核心能力：")
    for i, cap in enumerate(role["capabilities"], 1):
        print(f"  {i:>2}. {cap}")
    print("\n推荐入口：")
    print(f"  python guagua.py call {role['id']} --help")
    print(f"  python guagua.py call {role['id']} manifest")
    print(f"  python guagua.py chat --role {role['id']} --intent \"你的目标\"")
    if role["id"] == "r01":
        print('  python guagua.py plan "你的经营目标"')
        print("  python guagua.py dispatch --all")
    return 0


def cmd_call(args: argparse.Namespace) -> int:
    role = resolve_role(args.role)
    agent = _require_agent(role)
    forwarded = list(args.agent_args or [])
    if forwarded and forwarded[0] == "--":
        forwarded = forwarded[1:]
    if not forwarded:
        forwarded = ["--help"]
    # 关键：在角色目录执行，保证文档里的 examples/、workspace/ 相对路径可用。
    if not getattr(args, "as_task", False):
        return _run([PYTHON, agent, *forwarded], cwd=agent.parent)

    # D+ / D4：按需留痕。只记录「这次调用发生过」，不代表结果已被审计。
    proc = _run_capture([PYTHON, agent, *forwarded], cwd=agent.parent, timeout=1800)
    sys.stdout.write(proc.stdout or "")
    sys.stderr.write(proc.stderr or "")
    result = {}
    marker = "__AGENT_RESULT__ "
    for line in (proc.stdout or "").splitlines():
        if line.startswith(marker):
            try:
                result = json.loads(line[len(marker):])
            except json.JSONDecodeError:
                pass
    trace = {
        "schema": "guagua.call_trace/v1",
        "audit": "trace_only",
        "role": role["id"],
        "argv": forwarded,
        "returncode": int(proc.returncode),
        "status": "done" if proc.returncode == 0 else "failed",
        "result": result,
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    try:
        from core.base import workspace as _ws
        _d = os.path.join(_ws.default_root(), "traces")
        os.makedirs(_d, exist_ok=True)
        _p = os.path.join(_d, f"{time.strftime('%Y%m%d-%H%M%S')}-{role['id']}.json")
        with open(_p, "w", encoding="utf-8") as _f:
            json.dump(trace, _f, ensure_ascii=False, indent=1)
        trace["trace_path"] = _p
    except OSError:
        pass
    print(json.dumps({"audit": "trace_only", "trace": trace},
                     ensure_ascii=False, indent=1))
    return int(proc.returncode)


def cmd_prompt(args: argparse.Namespace) -> int:
    """唯一提示词入口：按角色知识域组装 system prompt（输出到 stdout 或文件）。

    `chat` 子命令保留一个版本做别名，下一版本删除。
    """
    from shared.chat_cli import handle_chat
    role = resolve_role(args.role)
    ns = argparse.Namespace(intent=args.intent, domains=args.domains,
                            output=args.output, vector=args.vector)
    return handle_chat(ns, role["id"])


def cmd_chat(args: argparse.Namespace) -> int:
    print("[guagua] 提示：chat 已废弃，请改用 "
          "`python guagua.py prompt --role ... --intent ...`", file=sys.stderr)
    return cmd_prompt(args)


def cmd_project(args: argparse.Namespace) -> int:
    """项目资产根：init 建骨架 / show 看元数据。项目根必须在团外。"""
    from core.base import paths, project as project_mod
    try:
        if args.action == "init":
            target = args.path or str(paths.project_root(None))
            res = project_mod.init(target, industry=args.industry, name=args.name)
            print(json.dumps(res, ensure_ascii=False, indent=1))
            return 0 if res.get("ok") else 1
        proj = project_mod.load(args.path)
        doc = proj.to_dict()
        doc["ok"] = True
        doc["project_file_exists"] = (proj.root / project_mod.PROJECT_FILE).is_file()
        print(json.dumps(doc, ensure_ascii=False, indent=1))
        return 0
    except paths.BoundaryError as exc:
        print(f"[guagua] {exc}", file=sys.stderr)
        return 2


def cmd_plan(args: argparse.Namespace) -> int:
    role = by_id("r01")
    agent = _require_agent(role)
    cmd = [PYTHON, agent, "plan", "--intent", args.intent]
    if getattr(args, "project", None):
        cmd += ["--project", args.project]
    return _run(cmd, cwd=ROOT)


def cmd_dispatch(args: argparse.Namespace) -> int:
    role = by_id("r01")
    agent = _require_agent(role)
    cmd = [PYTHON, agent, "run"]
    if args.all:
        cmd.append("--all")
    if args.task:
        cmd += ["--task", args.task]
    if args.limit:
        cmd += ["--limit", str(args.limit)]
    if not args.all and not args.task:
        raise SystemExit("[guagua] 请指定 --all 或 --task <task_id>")
    return _run(cmd, cwd=ROOT)


def cmd_run(args: argparse.Namespace) -> int:
    """统一入口路由器（D+）：判断该走 single / inline / card，默认只给建议。

    只做“选路 + 生成等价命令”，不新增执行语义；加 --execute 才真正转发。
    """
    intent = (getattr(args, "intent", None) or "").strip()
    role = (getattr(args, "role", None) or "").strip()
    project_dir = getattr(args, "dir", None)
    out_dir = getattr(args, "out", None)
    source = getattr(args, "source", None)
    claims = getattr(args, "claims", None)
    forwarded = list(getattr(args, "run_args", None) or [])
    if forwarded and forwarded[0] == "--":
        forwarded = forwarded[1:]

    if role:
        argv = ["call", role, *forwarded]
        mode, reason = "single", "指定了 --role：单角色调用，不涉及任务交接"
    elif source == "cards" or claims:
        if not (intent and project_dir and out_dir and claims):
            print(json.dumps({"ok": False, "stage": "route",
                              "error": "--source cards 需要 --intent --dir --out --claims"},
                             ensure_ascii=False, indent=1))
            return 2
        argv = ["report", "run-line", "--intent", intent,
                "--dir", project_dir, "--out", out_dir, "--source", "cards"]
        if claims:
            argv += ["--claims", claims]
        mode, reason = "card", "收卡编译：报告由多角色 claims 合并后出具"
    elif getattr(args, "report", False) or (project_dir and out_dir):
        if not (intent and out_dir):
            print(json.dumps({"ok": False, "stage": "route",
                              "error": "出报告需要 --intent 与 --out（数据型再加 --dir）"},
                             ensure_ascii=False, indent=1))
            return 2
        argv = ["report", "run-line", "--intent", intent, "--out", out_dir]
        if project_dir:
            argv += ["--dir", project_dir]
        if source:
            argv += ["--source", source]
        mode, reason = "inline", "数据已在项目目录：报告层单进程取数，不派卡"
    elif intent:
        argv = ["plan", intent]
        mode, reason = "card", "只有意图：需要 R01 拆卡给多角色协作"
    else:
        print(json.dumps({"ok": False, "stage": "route",
                          "error": "至少给 --intent，或 --role 指定单角色",
                          "usage": [
                              "python guagua.py run --role r06 -- --help",
                              "python guagua.py run --intent \"本周库存怎么补\"",
                              "python guagua.py run --intent \"...\" --dir <项目> --out <目录>",
                          ]}, ensure_ascii=False, indent=1))
        return 2

    if (getattr(args, "project", None) and argv[0] in ("report", "plan")
            and "--project" not in argv):
        argv += ["--project", args.project]

    payload = {
        "ok": True,
        "mode": mode,
        "reason": reason,
        "command": "python guagua.py " + " ".join(shlex.quote(x) for x in argv),
        "argv": argv,
    }
    if not args.execute:
        payload["next"] = "确认无误后加 --execute 直接执行；或复制 command 自行执行"
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        return 0
    payload["executed"] = True
    print(json.dumps(payload, ensure_ascii=False, indent=1))
    return _run([PYTHON, str(ROOT / "guagua.py"), *argv], cwd=ROOT)


def cmd_status(_: argparse.Namespace) -> int:
    role = by_id("r01")
    agent = _require_agent(role)
    proc = _run_capture([PYTHON, agent, "status"], cwd=ROOT, timeout=90)
    marker = "__AGENT_RESULT__ "
    line = next((x for x in (proc.stdout or "").splitlines() if x.startswith(marker)), "")
    if not line:
        # 解析失败时保留原始输出，不隐藏信息。
        sys.stdout.write(proc.stdout or "")
        sys.stderr.write(proc.stderr or "")
        return int(proc.returncode)

    try:
        data = json.loads(line[len(marker):])
    except json.JSONDecodeError:
        print(line)
        return 0

    tasks = data.get("tasks", [])
    counts: Counter = Counter()
    attention: List[str] = []
    for task in tasks:
        m = re.match(r"^\S+\s+(\w+)\s+", task)
        status = m.group(1) if m else "unknown"
        counts[status] += 1
        if status in {"pending", "running", "failed"}:
            attention.append(task)

    print("R01 · 任务卡状态")
    print("=" * 72)
    print(f"总数: {data.get('task_count', len(tasks))}")
    for status, count in counts.most_common():
        print(f"  {status:<10} {count}")
    if attention:
        print("\n需要关注（pending / running / failed，最多显示 20 条）：")
        for task in attention[:20]:
            print(f"  {task}")
        if len(attention) > 20:
            print(f"  ... 另有 {len(attention) - 20} 条")
    else:
        print("\n没有 pending / running / failed 任务。")
    print("\n完整原始输出: python guagua.py call r01 status")
    return 0


def _demo_one(role: Dict[str, Any]) -> int:
    agent = _require_agent(role)
    if role["id"] == "r03":
        print(f"\n===== {role['id']} · {role['name']} · demo =====", flush=True)
        print("[skip] R03 未提供 demo 子命令；请直接调用专家技能，例如：")
        print("       python guagua.py call r03 aigov aiclassify --input examples/aigov_aiclassify.json")
        return 0
    print(f"\n===== {role['id']} · {role['name']} · demo =====", flush=True)
    return _run([PYTHON, agent, "demo"], cwd=agent.parent)


def cmd_demo(args: argparse.Namespace) -> int:
    if args.all:
        failed = []
        for role in ROLES:
            code = _demo_one(role)
            if code != 0:
                failed.append(role["id"])
        print("\n" + "=" * 72)
        if failed:
            print(f"[guagua] demo 完成，失败角色: {', '.join(failed)}")
            return 1
        print("[guagua] 全部角色 demo 完成。")
        return 0
    role = resolve_role(args.role or "r01")
    return _demo_one(role)


def cmd_check(args: argparse.Namespace) -> int:
    """逐个执行 `agent.py --help`，证明 20 个角色的入口都可启动。"""
    rows = []
    failed = []
    started = time.time()
    for role in ROLES:
        agent = _role_agent(role)
        if not agent.exists():
            rows.append([role["id"], role["name"], "MISSING", "-", ""])
            failed.append(role["id"])
            continue
        t0 = time.time()
        try:
            proc = _run_capture([PYTHON, agent, "--help"], cwd=agent.parent, timeout=60)
            ok = proc.returncode == 0
            detail = "" if ok else (proc.stderr or proc.stdout or "")[-300:].replace("\n", " ")
        except subprocess.TimeoutExpired:
            ok = False
            detail = "TIMEOUT"
        ms = int((time.time() - t0) * 1000)
        rows.append([role["id"], role["name"], "PASS" if ok else "FAIL", f"{ms}ms", detail])
        if not ok:
            failed.append(role["id"])
    print("蛙蛙呱呱 · 20 角色入口体检\n")
    _print_table(["ID", "代号", "结果", "耗时", "错误摘要"], rows)
    print(f"\n总耗时 {time.time() - started:.1f}s；通过 {len(ROLES) - len(failed)}/{len(ROLES)}")
    if failed:
        print(f"失败角色: {', '.join(failed)}")
        return 1
    print("全部角色入口可用。下一步: python guagua.py roles")
    return 0


# 默认快检：单项都在秒级到十几秒，适合提交前跑。
AUDIT_FAST = [
    ("dead-code", ["scripts/check_dead_code.py", "--check"]),
    ("convergence", ["scripts/check_convergence.py"]),
    ("doc-consistency", ["scripts/check_doc_consistency.py"]),
    ("prompt-system", ["scripts/check_prompt_system.py"]),
    ("thresholds", ["scripts/check_threshold_consistency.py"]),
    ("agent-packs", ["scripts/gen_agent_packs.py", "--check"]),
    ("experts", ["scripts/gen_experts.py", "--check"]),
    ("skill-layer", ["scripts/audit_skill_layer.py", "--check-refs", "--min", "75"]),
    ("skill-gate", ["scripts/check_skill_gate.py"]),
    ("dsh-sync", ["scripts/sync_dsh_skills.py", "--check"]),
    ("trae-sync", ["scripts/sync_trae_skill.py", "--check"]),
    ("project-boundary", ["scripts/check_project_boundary.py"]),
    ("brief-contract", ["scripts/check_brief_contract.py"]),
    ("report-isolation", ["scripts/check_report_isolation.py"]),
    ("licenses", ["scripts/check_third_party_licenses.py"]),
]
# --full 追加：报告线 / 升级线 CI 与全量单测（分钟级）。
AUDIT_FULL = [
    ("report-ci", ["scripts/ci_report_checks.py"]),
    ("upgrade-ci", ["scripts/ci_upgrade_checks.py"]),
    ("pytest", ["-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"]),
]


#: 需要先在本地跑一次生成（setup）才有东西可校验的项：未生成时记 SETUP，不算失败。
#: `dsh-sync` 把技能镜像写到 projectRoot/.dsh/skills（仓外、不入库），fresh clone 必然为空。
SETUP_CHECKS = {"dsh-sync"}


def cmd_audit(args: argparse.Namespace) -> int:
    """一键体检：默认跑快检；--full 追加报告线/升级线 CI 与全量单测。"""
    checks = list(AUDIT_FAST) + (list(AUDIT_FULL) if getattr(args, "full", False) else [])
    rows, failed = [], []
    started = time.time()
    for name, extra in checks:
        t0 = time.time()
        try:
            proc = _run_capture([PYTHON, *extra], cwd=ROOT, timeout=1800)
            ok = proc.returncode == 0
            detail = "" if ok else ((proc.stderr or proc.stdout or "").strip()
                                    .splitlines() or [""])[-1][:120]
        except subprocess.TimeoutExpired:
            ok = False
            detail = "TIMEOUT"
        ms = int((time.time() - t0) * 1000)
        status = "PASS" if ok else ("SETUP" if name in SETUP_CHECKS else "FAIL")
        rows.append([name, status, f"{ms}ms", detail])
        if status == "FAIL":
            failed.append(name)
    set_up = [r[0] for r in rows if r[1] == "SETUP"]
    passed = sum(1 for r in rows if r[1] == "PASS")
    print(f"蛙蛙呱呱 · 一键体检（{len(checks)} 项）\n")
    _print_table(["检查", "结果", "耗时", "错误摘要"], rows)
    print(f"\n总耗时 {time.time() - started:.1f}s；通过 {passed}/{len(checks)}"
          + (f"；待 setup: {', '.join(set_up)}" if set_up else ""))
    if failed:
        print(f"失败项: {', '.join(failed)}")
        return 1
    if not getattr(args, "full", False):
        print("快检全绿。发布前请再跑: python guagua.py audit --full")
    return 0


def _memory_summary() -> Dict[str, Any]:
    """汇总全部角色记忆池的体积，供 doctor / gc 使用。"""
    from core.memory_guard import HARD_LIMIT_BYTES, SOFT_LIMIT_BYTES, file_size, iter_memory_files
    files = iter_memory_files(str(ROOT))
    sizes = [(path, file_size(path)) for path in files]
    total = sum(size for _, size in sizes)
    biggest = max(sizes, key=lambda item: item[1]) if sizes else (None, 0)
    return {"files": files, "sizes": sizes, "total": total,
            "biggest": biggest, "soft": SOFT_LIMIT_BYTES, "hard": HARD_LIMIT_BYTES}


def _memory_health(mem: Dict[str, Any]) -> Optional[str]:
    """记忆池体积哨兵：返回告警文案，正常时返回 None。"""
    if mem["biggest"][1] > mem["hard"]:
        return "[FAIL] 有记忆池超过 100 MB：python guagua.py gc"
    if mem["biggest"][1] > mem["soft"]:
        return "[WARN] 有记忆池超过 2 MB：建议 python guagua.py gc"
    return None


def cmd_gc(args: argparse.Namespace) -> int:
    """记忆池护栏：裁剪过期快照 / 隔离异常体积文件。"""
    from core.memory_guard import format_report, gc as run_gc
    summary = run_gc(str(ROOT), keep_last=args.keep_last, dry_run=args.dry_run)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(format_report(summary))
    return 0


def cmd_capabilities(args: argparse.Namespace) -> int:
    """能力目录：谁拥有、谁能用、是代码技能还是规范。"""
    from shared import capabilities as cap_mod

    if args.id:
        cap = cap_mod.get(args.id)
        if not cap:
            print(f"未找到能力：{args.id}")
            return 1
        print(f"{cap['id']} · {cap['title']}")
        print(f"  形态：{cap['kind']}   负责：{cap['owner']}   消费方：{', '.join(cap['consumers']) or '—'}")
        print(f"  触发词：{' / '.join(cap['triggers'])}")
        card = cap_mod.card_path(cap)
        print(f"  载体：{os.path.relpath(card, ROOT).replace(os.sep, '/')}")
        if cap["entry"]:
            print(f"  命令：python agent.py {cap['entry']['skill']} {' / '.join(cap['entry']['actions'])}")
        else:
            print("  形态：规范（无独立命令，按能力卡规则执行）")
        print(f"  定位：{cap['summary']}")
        print("\n规则要点：")
        for rule in cap["rules"]:
            print(f"  - {rule}")
        return 0

    if args.observed:
        with open(cap_mod.CATALOG_PATH, encoding="utf-8") as fh:
            doc = json.load(fh)
        obs = doc.get("observed_actions") or []
        if args.json:
            print(json.dumps({"observed_actions": obs,
                              "audit": doc.get("audit", {}),
                              "entry_mismatch": doc.get("entry_mismatch", [])},
                             ensure_ascii=False, indent=2))
            return 0
        print(f"蛙蛙呱呱 · 已观测但尚无能力卡的调用（{len(obs)} 组）\n")
        print("这些 action 在运行日志里真实发生过，但目录里还没有对应能力卡。")
        print("它们是下一批升级的**真实候选**，不是凭空拟的名单。\n")
        rows = [[o.get("role", ""), f"{o.get('skill')}.{o.get('action')}",
                 o.get("calls", 0), o.get("ok", 0), o.get("fail", 0),
                 (o.get("last_seen") or "")[:10], o.get("suggested_pack") or "—"]
                for o in obs]
        _print_table(["角色", "skill.action", "调用", "通过", "失败", "最近", "建议并入"],
                     rows)
        mm = doc.get("entry_mismatch") or []
        if mm:
            print(f"\nentry 声明与实际调用不一致（{len(mm)} 条）：")
            for m in mm:
                print(f"  {m['capability']}（{m['skill']}）未声明 action: {m['observed_extra_actions']}")
        print("\n刷新方式：python scripts/sync_catalog_observed.py")
        print("漂移门禁：python scripts/capability_usage.py --check")
        return 0

    caps = cap_mod.list_caps(role=args.role, q=args.q, kind=args.kind,
                             status=args.status)
    if not caps:
        print("没有匹配的能力。")
        return 0
    rows = []
    STATUS_MARK = {"pack": "包", "active": "待升级", "merged": "已并入", "deprecated": "停用"}
    for cap in caps:
        st = cap.get("status", "active")
        mark = STATUS_MARK.get(st, st)
        if args.probe:
            mark += "/就绪" if os.path.isfile(cap_mod.card_path(cap)) else "/缺失"
        note = cap["title"]
        if st == "merged":
            note += f"（→ {cap.get('superseded_by', '?')}）"
        rows.append([cap["id"], cap["owner"], cap["kind"], mark, note])
    print(f"蛙蛙呱呱 · 能力目录（{len(rows)} 项，role={args.role or 'all'}）\n")
    widths = [max(len(str(r[i])) for r in rows + [["能力", "负责", "类型", "形态", "说明"]])
              for i in range(5)]
    header = ["能力", "负责", "类型", "形态", "说明"]
    print("  ".join(h.ljust(widths[i]) for i, h in enumerate(header)))
    print("  ".join("-" * widths[i] for i in range(5)))
    for r in rows:
        print("  ".join(str(r[i]).ljust(widths[i]) for i in range(5)))
    print("\n查看详情：python guagua.py capabilities --id <能力>")
    return 0


def cmd_skills(args: argparse.Namespace) -> int:
    """技能包目录：扫描 SKILL.md，输出供大模型/编排器选型的索引。

    只读 frontmatter，不加载正文 —— 与 Agent Skills 渐进披露口径一致。
    """
    from shared import skill_index as si

    if args.id:
        hit = next((s for s in si.list_skills() if s["id"] == args.id), None)
        if not hit:
            print(f"未找到技能包：{args.id}")
            return 1
        if args.json:
            print(json.dumps(hit, ensure_ascii=False, indent=2))
            return 0
        print(f"{hit['name']} · {hit['id']}（v{hit['version'] or '?'}）")
        print(f"  归属：{hit['owner'] or '?'}   形态：{hit['kind'] or '?'}   消费方：{', '.join(hit['consumers']) or '—'}")
        print(f"  触发词：{' / '.join(hit['triggers']) or '—'}")
        print(f"  文件：{hit['path']}（{hit['lines']} 行 / {hit['bytes']} 字节）")
        print(f"  门禁：{hit['verify'] or '无（按 SKILL.md §8 人工核对）'}")
        print(f"  入口：{hit['entry'] or '无独立命令'}")
        print(f"\n  描述：{hit['description']}")
        if hit["parse_error"]:
            print(f"\n  [WARN] {hit['parse_error']}")
        return 0

    skills = si.list_skills(role=args.role)
    if args.broken:
        skills = [s for s in skills if s["parse_error"]]
    if args.json:
        print(json.dumps({"skills": skills, "stats": si.stats()}, ensure_ascii=False, indent=2))
        return 0
    if not skills:
        print(f"没有已升级的技能包（role={args.role or 'all'}）。")
        print("把能力卡升级为技能包：参见 docs/SKILL-LAYER-SPEC.md，模板见 templates/SKILL.template.md")
        return 0

    st = si.stats()
    print(f"蛙蛙呱呱 · 技能包目录（{len(skills)} 项，role={args.role or 'all'}）")
    print(f"总数 {st['count']}｜有门禁 {st['with_verify']}｜有入口 {st['with_entry']}｜异常 {len(st['broken'])}\n")
    rows = []
    for s in skills:
        gate = "门禁" if s["verify"] else "人工"
        rows.append([s["id"], s["owner"], s["kind"] or "-", f"v{s['version'] or '?'}",
                     gate, (s["parse_error"] or "")[:24], s["description"][:38] + ("…" if len(s["description"]) > 38 else "")])
    _print_table(["技能包", "归属", "形态", "版本", "校验", "异常", "描述"], rows)
    print("\n查看详情：python guagua.py skills --id ecommerce-designer")
    print("机器可读：python guagua.py skills --json")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    from core.report import report_cli
    return int(report_cli.main(args.report_args))


def cmd_domain(args: argparse.Namespace) -> int:
    from core import domain_pack
    argv = ["--intent", args.intent]
    if args.out:
        argv += ["--out", args.out]
    if args.json:
        argv += ["--json"]
    return int(domain_pack.main(argv))


def cmd_collect(args: argparse.Namespace) -> int:
    """采集：`collect schema --url …` 生成草稿 + 试采 + 质量门（P2-5）。"""
    from core import collect_schema
    return int(collect_schema.main(list(args.collect_args)))


def _run_script(script: str, argv: list[str]) -> int:
    """把子命令透传给 scripts/ 下的独立脚本（保持零依赖与可单独运行）。"""
    import subprocess
    return int(subprocess.call([PYTHON, str(ROOT / "scripts" / script), *argv], cwd=str(ROOT)))


def cmd_consult(args: argparse.Namespace) -> int:
    return _run_script("consult.py", list(args.consult_args))


def cmd_mcp(args: argparse.Namespace) -> int:
    return _run_script("mcp_doctor.py", list(args.mcp_args))


def cmd_doctor(_: argparse.Namespace) -> int:
    print("蛙蛙呱呱 · 环境诊断")
    print("=" * 72)
    print(f"Python  : {sys.version.split()[0]}  ({PYTHON})")
    print(f"项目根  : {ROOT}")
    print(f"角色数  : {len(ROLES)}")
    print(f"chat.py : {'OK' if (ROOT / 'chat.py').exists() else 'MISSING'}")
    print(f"registry: {'OK' if (ROOT / 'core' / 'base' / 'registry.py').exists() else 'MISSING'}")
    if (ROOT / 'core' / 'memory_guard.py').exists():
        mem = _memory_summary()
        print(f"记忆池  : {len(mem['files'])} 个文件，合计 {mem['total'] / 1024:.1f} KB")
        if mem["biggest"][0]:
            rel = Path(mem["biggest"][0]).relative_to(ROOT).as_posix()
            print(f"          最大 {rel}  {mem['biggest'][1] / 1024:.1f} KB")
        warning = _memory_health(mem)
        if warning:
            print(warning)
    missing = [r["id"] for r in ROLES if not _role_agent(r).exists()]
    if missing:
        print(f"缺失入口: {', '.join(missing)}")
        return 1
    print("20 个 agent.py 均存在。")
    if sys.version_info < (3, 10):
        print("[WARN] 建议 Python 3.10+。")
    return cmd_check(argparse.Namespace())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="guagua.py",
        description="蛙蛙呱呱 20 角色统一入口：一个命令调用全部角色与全部技能。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "常用示例:\n"
            "  python guagua.py roles\n"
            "  python guagua.py call r06 --help\n"
            "  python guagua.py call r06 explore funnel --input examples/orders.csv --stage status\n"
            "  python guagua.py chat --role r06 --intent \"分析订单漏斗\"\n"
            '  python guagua.py plan "停车场一年营收最大化"\n'
            "  python guagua.py dispatch --all\n"
            "  python guagua.py check\n"
            "  python guagua.py gc --dry-run\n"
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("roles", help="列出 20 个角色")
    p.set_defaults(func=cmd_roles)

    p = sub.add_parser("info", help="查看一个角色的契约、能力与入口")
    p.add_argument("role", help="角色 ID / 中文名 / 目录名，如 r06 或 蛙得清")
    p.set_defaults(func=cmd_info)

    p = sub.add_parser(
        "call",
        help="调用角色的任意子命令（全部功能的总入口）",
        description="把参数原样转发给角色 agent.py；在角色目录执行，examples/ 路径可直接用。",
    )
    p.add_argument("--as-task", action="store_true",
                   help="按需留痕：写一条 workspace/traces 记录（trace_only，不代表已审计）")
    p.add_argument("role", help="角色 ID / 中文名 / 目录名")
    p.add_argument("agent_args", nargs=argparse.REMAINDER, help="传给 agent.py 的参数；为空则显示 --help")
    p.set_defaults(func=cmd_call)

    p = sub.add_parser("prompt", help="唯一提示词入口：按角色知识域组装 system prompt")
    p.add_argument("--role", required=True, help="角色 ID")
    p.add_argument("--intent", required=True, help="你的意图/问题")
    p.add_argument("--domains", default=None, help="限定知识域，逗号分隔")
    p.add_argument("--output", default=None, help="输出文件（默认打印到 stdout）")
    p.add_argument("--vector", action="store_true", help="启用向量检索（如已配置）")
    p.set_defaults(func=cmd_prompt)

    p = sub.add_parser("chat", help="[已废弃] 同 prompt；下一版本删除")
    p.add_argument("--role", required=True, help="角色 ID")
    p.add_argument("--intent", required=True, help="你的意图/问题")
    p.add_argument("--domains", default=None, help="限定知识域，逗号分隔")
    p.add_argument("--output", default=None, help="输出文件")
    p.add_argument("--vector", action="store_true", help="启用向量检索（如已配置）")
    p.set_defaults(func=cmd_chat)

    p = sub.add_parser("project", help="项目资产根：init 建骨架 / show 看元数据（在团外）")
    p.add_argument("action", choices=("init", "show"), help="init=建目录+project.yaml；show=看元数据")
    p.add_argument("path", nargs="?", default=None,
                   help="项目根路径（init 缺省用 GUAGUA_PROJECT 或 <repo>/projects）")
    p.add_argument("--industry", default=None, help="行业（只写元数据，不注入事实）")
    p.add_argument("--name", default=None, help="项目显示名")
    p.set_defaults(func=cmd_project)

    p = sub.add_parser("plan", help="让 R01 把经营意图拆成任务卡（含 expert_brief）")
    p.add_argument("intent", help="经营意图，如：停车场一年营收最大化")
    p.add_argument("--project", default=None,
                   help="项目资产根（默认 GUAGUA_PROJECT 或 <repo>/projects）")
    p.set_defaults(func=cmd_plan)

    p = sub.add_parser("dispatch", help="让 R01 执行任务卡并验收")
    p.add_argument("--all", action="store_true", help="执行所有依赖就绪的任务")
    p.add_argument("--task", default=None, help="只执行指定 task_id")
    p.add_argument("--limit", type=int, default=None, help="最多执行几张卡")
    p.set_defaults(func=cmd_dispatch)

    p = sub.add_parser(
        "run",
        help="统一入口路由器：判断该走 single / inline / card（默认只给建议）",
        description="只做选路与生成等价命令；加 --execute 才真正执行。\n"
                    "  python guagua.py run --role r06 -- --help\n"
                    "  python guagua.py run --intent \"本周库存怎么补\"\n"
                    "  python guagua.py run --intent \"...\" --dir <项目> --out <目录>",
    )
    p.add_argument("--intent", default=None, help="你想完成的事")
    p.add_argument("--role", default=None, help="单角色调用时指定角色")
    p.add_argument("--dir", default=None, help="数据项目目录（出报告时）")
    p.add_argument("--out", default=None, help="报告输出目录（出报告时）")
    p.add_argument("--project", default=None,
                   help="项目资产根（默认 GUAGUA_PROJECT 或 <repo>/projects）")
    p.add_argument("--report", action="store_true", help="目标是出报告")
    p.add_argument("--source", choices=("data", "cards"), default=None,
                   help="报告取数来源：data=报告层直接算；cards=收卡编译（需 --claims）")
    p.add_argument("--claims", default=None, help="收卡产物 claims_merged.json")
    p.add_argument("--execute", action="store_true", help="按建议真正执行")
    p.add_argument("run_args", nargs=argparse.REMAINDER, help="-- 之后的参数原样转发")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("status", help="查看任务卡依赖与状态")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("demo", help="运行角色自带的 demo")
    p.add_argument("role", nargs="?", default=None, help="角色 ID；默认 r01")
    p.add_argument("--all", action="store_true", help="依次运行全部角色 demo")
    p.set_defaults(func=cmd_demo)

    p = sub.add_parser("check", help="体检全部 20 个角色入口")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("audit", help="一键体检：默认快检；--full 加报告线/升级线 CI 与单测")
    p.add_argument("--full", action="store_true",
                   help="追加 ci_report_checks / ci_upgrade_checks / pytest")
    p.set_defaults(func=cmd_audit)

    p = sub.add_parser("capabilities", help="能力目录：谁拥有 / 谁能用 / 形态（代码或规范）")
    p.add_argument("--role", default=None, help="角色 ID（如 r11）：查自己负责或可消费的能力")
    p.add_argument("--id", default=None, help="能力 ID（如 rednote-post）")
    p.add_argument("--q", default=None, help="按名称/触发词搜索")
    p.add_argument("--kind", default=None, choices=["skill", "multi", "mcp"])
    p.add_argument("--status", default=None,
                   choices=["pack", "active", "merged", "deprecated"],
                   help="按状态过滤：pack=已升级技能包 / active=待升级 / merged=已并入新包 / deprecated=停用")
    p.add_argument("--probe", action="store_true", help="显示就绪探测（本地只读，不联网）")
    p.add_argument("--observed", action="store_true",
                   help="列出「日志里真实发生过、但目录尚无能力卡」的调用（下一批升级候选）")
    p.add_argument("--json", action="store_true",
                   help="机器可读输出（当前仅 --observed 支持）")
    p.set_defaults(func=cmd_capabilities)

    p = sub.add_parser("gc", help="记忆池护栏：裁剪过期快照 / 隔离异常体积文件",
        description="扫描全部 rXX-*/workspace/session_state*.json："
                    "超过 2 MB 裁到最近 N 条快照，超过 100 MB 整份隔离为 .bak。",
    )
    p.add_argument("--dry-run", action="store_true", help="只出报告，不改文件")
    p.add_argument("--keep-last", type=int, default=50, help="保留最近多少条快照（默认 50）")
    p.add_argument("--json", action="store_true", help="输出机器可读 JSON")
    p.set_defaults(func=cmd_gc)

    p = sub.add_parser("skills", help="技能包目录：SKILL.md 选型索引（只读 frontmatter）",
        description="扫描各角色 references/capabilities/<id>/SKILL.md，"
                    "输出 name/description/kind/verify 索引。正文不加载，符合渐进披露口径。")
    p.add_argument("--role", default=None, help="角色 ID（如 r10）")
    p.add_argument("--id", default=None, help="技能包 ID（如 ecommerce-designer）")
    p.add_argument("--json", action="store_true", help="输出机器可读 JSON（供编排器/多模型接入层使用）")
    p.add_argument("--broken", action="store_true", help="只显示 frontmatter 解析异常的技能包")
    p.set_defaults(func=cmd_skills)

    p = sub.add_parser("report",
        help="唯一报告产线：直接给指令即可（也接受 run-line / check / charts / plan / gaps）",
        description="一条命令出报告：\n"
                    "  python guagua.py report \"你的问题\" --dir <项目> --out <目录> [--pdf]\n"
                    "报告只有一个作者（R01）。旧 build/decide/produce/pack/research/run 已删除；"
                    "产线地图见 docs/REPORT-LINES.md。")
    p.add_argument("report_args", nargs=argparse.REMAINDER)
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("collect", help="采集：schema 生成草稿并试采（P2-5）")
    p.add_argument("collect_args", nargs=argparse.REMAINDER)
    p.set_defaults(func=cmd_collect)

    p = sub.add_parser("domain", help="业务线 → 领域编队 + 专家作战计划（20 角色领域包）")
    p.add_argument("--intent", required=True, help="业务线或经营意图")
    p.add_argument("--out", default=None, help="输出 Markdown（同名 .json 一并落盘）")
    p.add_argument("--json", action="store_true", help="输出机器可读计划")
    p.set_defaults(func=cmd_domain)

    p = sub.add_parser("consult", help="咨询 8 阶段：start/submit/sign/advance/status/render/check")
    p.add_argument("consult_args", nargs=argparse.REMAINDER)
    p.set_defaults(func=cmd_consult)

    p = sub.add_parser("mcp", help="MCP 槽位：list/doctor/template/add")
    p.add_argument("mcp_args", nargs=argparse.REMAINDER)
    p.set_defaults(func=cmd_mcp)

    p = sub.add_parser("doctor", help="环境诊断 + 全部角色入口体检")
    p.set_defaults(func=cmd_doctor)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
