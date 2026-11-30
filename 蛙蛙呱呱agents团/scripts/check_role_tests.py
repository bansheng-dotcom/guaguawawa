#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""20 角色端到端验收：逐个执行 `<role>/run_tests.py`，任一非 0 即失败。

为什么不是直接 `pytest r*/tests`：
    20 个角色目录都叫 `tests`，其中 7 个带 `__init__.py`、13 个没有，
    一次性收集会抛 ImportPathMismatchError。所以按角色隔离子进程执行，
    与各角色 README「python run_tests.py」的口径一致。

用法：
    python scripts/check_role_tests.py                 # 全部 20 个
    python scripts/check_role_tests.py --role r06 r14  # 指定角色
    python scripts/check_role_tests.py --json          # 机器可读
    python scripts/check_role_tests.py --timeout 900   # 单角色超时秒数
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROLE_RE = re.compile(r"^r\d\d-")
#: 断言共享 workspace/runlog 的角色，并行会串台，只能串行
SERIAL_ROLES = {"r01-waquanju-ceo", "r02-wapaibu-coo"}


def role_dirs():
    for name in sorted(os.listdir(ROOT)):
        path = os.path.join(ROOT, name)
        if os.path.isdir(path) and ROLE_RE.match(name):
            yield name, path


def _kill_tree(proc) -> None:
    """超时必须杀整棵进程树：角色测试会再起子进程，只杀直接子进程会留下孙子进程占住管道。"""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                       capture_output=True)
    else:
        import signal
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            proc.kill()


def run_role(name: str, path: str, timeout: int) -> dict:
    script = os.path.join(path, "run_tests.py")
    if not os.path.isfile(script):
        return {"role": name, "ok": False, "reason": "缺 run_tests.py"}
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1",
               PYTHONDONTWRITEBYTECODE="1",
               PYTHONPATH=ROOT + os.pathsep + os.environ.get("PYTHONPATH", ""))
    kwargs = {"cwd": path, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE,
              "text": True, "encoding": "utf-8", "errors": "replace", "env": env}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    proc = subprocess.Popen([sys.executable, "run_tests.py"], **kwargs)
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        try:
            proc.communicate(timeout=10)
        except Exception:  # noqa: BLE001
            pass
        return {"role": name, "ok": False, "reason": f"超时 >{timeout}s"}
    out = (stdout or "") + (stderr or "")
    fails = [ln.strip() for ln in out.splitlines() if ln.strip().startswith("FAIL")]
    summary = ""
    for ln in reversed(out.splitlines()):
        s = ln.strip()
        if ("通过" in s and "失败" in s) or "ALL GREEN" in s or "全绿" in s or "FAILED" in s:
            summary = s
            break
    return {"role": name, "ok": proc.returncode == 0,
            "returncode": proc.returncode, "summary": summary,
            "failures": fails[:5]}


def main() -> int:
    ap = argparse.ArgumentParser(prog="check_role_tests")
    ap.add_argument("--role", nargs="*", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--jobs", type=int, default=0,
                    help="并行角色数（0=自动，取 CPU 数且不超过 6）")
    args = ap.parse_args()

    targets = [(name, path) for name, path in role_dirs()
               if not args.role or name[:3] in args.role or name in args.role]
    jobs = args.jobs or min(6, os.cpu_count() or 4)
    jobs = max(1, min(jobs, len(targets) or 1))

    # 2026-11-30：单角色实测约 95 秒，20 个串行约 31 分钟，看起来像“跑不完”。
    # 角色之间互不共享目录（各自 run_tests.py 用本角色目录下的临时文件），
    # 因此按角色并行，默认最多 6 路。
    # 例外：断言共享 workspace/runlog 的角色并行会串台（r02 实测），单独串行跑。
    serial = [t for t in targets if t[0] in SERIAL_ROLES]
    parallel = [t for t in targets if t[0] not in SERIAL_ROLES]
    results = []
    if jobs == 1:
        for name, path in targets:
            r = run_role(name, path, args.timeout)
            results.append(r)
            if not args.json:
                _print_role(r)
    else:
        from concurrent.futures import ThreadPoolExecutor, as_completed
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futs = {pool.submit(run_role, n, p, args.timeout): n
                    for n, p in parallel}
            for fut in as_completed(futs):
                r = fut.result()
                results.append(r)
                if not args.json:
                    _print_role(r)
        for name, path in serial:
            r = run_role(name, path, args.timeout)
            results.append(r)
            if not args.json:
                _print_role(r)
        results.sort(key=lambda r: r["role"])

    bad = [r for r in results if not r["ok"]]
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=1))
        return 0 if not bad else 1
    print(f"--- {len(results) - len(bad)}/{len(results)} 角色端到端验收通过"
          f"（并行 {jobs} 路）")
    return 0 if not bad else 1


def _print_role(r: dict) -> None:
    mark = "PASS" if r["ok"] else "FAIL"
    print(f"{mark:4} {r['role']}  {r.get('summary') or r.get('reason', '')}")
    for f in r.get("failures") or []:
        print("       ", f)


if __name__ == "__main__":
    raise SystemExit(main())
