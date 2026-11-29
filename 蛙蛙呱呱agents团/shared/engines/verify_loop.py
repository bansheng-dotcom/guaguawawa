# -*- coding: utf-8 -*-
"""闭环验证层（共享实现）：契约校验 × 真实执行 × 结构校验 × 对抗评审。

收敛来源：r02–r20 共 19 份 verify_loop.py（2026-11-29，合计 3584 行）。
角色差异全部下沉为类属性（ROLE / MAX_ROUNDS / PASS_THRESHOLD /
REQUIRED_CHECKS / CLEAN_ROWS / DIRTY_ROWS / MATRIX / ACTIONS 及输出格式位），
角色文件只保留原函数名、原默认值、原返回结构与薄委托。

覆盖的四种闭环形态：
  - matrix      ：干净/脏夹具矩阵，双契约 + 评审 + ok 语义（r05、r07–r20）
  - envelope    ：c.result/ck 信封式矩阵（r04）
  - actions     ：动作函数直跑 + 输入输出契约（r02）
  - round_loop  ：逐动作「跑到绿」轮次循环（r03）
  - plan        ：工作区取样 + argv 计划 + 闭环汇总（r06）
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from typing import Any, Dict, List, Sequence, Tuple


class VerifyLoopCore:
    """参数化闭环校验内核；子类只填数据与格式位，不复制流程。"""

    # ------------------------------------------------------------------ #
    # 通用参数
    # ------------------------------------------------------------------ #
    ROLE: str = "shared"
    MAX_ROUNDS: int = 3
    PASS_THRESHOLD: float = 1.0
    REQUIRED_CHECKS: Tuple[str, ...] = ("ok", "msg", "dim", "sev")
    TIMEOUT: int = 60
    RESULT_MARK: str = "__AGENT_RESULT__ "
    TITLE: str = "每个技能产出的验证闭环"

    # 角色目录 / 模块依赖（由适配器注入）
    HERE: str = ""
    EX_DIR: str = ""
    CONTRACTS: Any = None
    REVIEW: Any = None
    COMMON: Any = None

    # matrix 形态
    CLEAN_ROWS: Sequence[tuple] = ()
    DIRTY_ROWS: Sequence[tuple] = ()
    MATRIX: List[Dict[str, Any]] = []
    HAS_EXTRA: bool = False
    ENV_UTF8: bool = False
    PARSE_TOLERANT: bool = False
    REVIEW_MODE: str = "ok"              # ok | verdict
    REVIEW_ROUTE: bool = True
    ROW_VERDICT: bool = True
    SKILL_WIDTH: int = 24
    INPUT_WIDTH: int = 30
    CLI_FIELD: str = "verdict"           # verdict | exit

    # actions / round_loop / plan 形态
    ACTIONS: Sequence[tuple] = ()
    TOOL: str = ""
    META_ACTIONS: frozenset = frozenset()

    # ------------------------------------------------------------------ #
    # 判定阈值
    # ------------------------------------------------------------------ #
    def passes(self, passed: int, total: int, failed: int) -> bool:
        if failed == 0:
            return True
        return bool(total) and (passed / total) >= self.PASS_THRESHOLD

    # ------------------------------------------------------------------ #
    # matrix 形态（r05、r07–r20）
    # ------------------------------------------------------------------ #
    def build_matrix(self) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for item in self.CLEAN_ROWS:
            row: Dict[str, Any] = {"skill": item[0], "action": item[1],
                                   "input": os.path.join(self.EX_DIR, item[2])}
            if self.HAS_EXTRA:
                row["extra"] = list(item[3])
            row.update({"expect_ok": True, "full_check": True})
            rows.append(row)
        for item in self.DIRTY_ROWS:
            row = {"skill": item[0], "action": item[1],
                   "input": os.path.join(self.EX_DIR, item[2])}
            if self.HAS_EXTRA:
                row["extra"] = list(item[3])
            row.update({"expect_ok": False, "full_check": False})
            rows.append(row)
        return rows

    def run_subprocess_step(self, skill: str, action: str, input_path: str,
                            extra: Any = None):
        cmd = [sys.executable, "agent.py", skill, action, "--input", input_path]
        if extra is not None:
            cmd = cmd + list(extra)
        env = None
        if self.ENV_UTF8:
            env = dict(os.environ)
            env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.run(cmd, cwd=self.HERE, capture_output=True, text=True,
                              encoding="utf-8", errors="replace",
                              timeout=self.TIMEOUT, env=env)
        result = None
        for line in (proc.stdout or "").splitlines():
            if line.startswith(self.RESULT_MARK):
                payload = line[len(self.RESULT_MARK):]
                if self.PARSE_TOLERANT:
                    try:
                        result = json.loads(payload)
                    except ValueError:
                        result = None
                else:
                    result = json.loads(payload)
                break
        return result, proc.returncode

    def _review_failed(self, rv: Dict[str, Any]) -> bool:
        if self.REVIEW_MODE == "verdict":
            return rv["verdict"] != "PASS"
        return not rv["ok"]

    def _review_note(self, rv: Dict[str, Any]) -> str:
        if self.REVIEW_ROUTE:
            return (f"对抗评审未过：{rv.get('failure_category')} "
                    f"route={rv.get('route')}")
        return f"对抗评审未过：{rv.get('failure_category')}"

    def run_matrix(self) -> Dict[str, Any]:
        rows: List[Dict[str, Any]] = []
        passed = 0
        failed = 0
        for spec in self.MATRIX:
            skill, action = spec["skill"], spec["action"]
            expect_ok = spec["expect_ok"]
            full_check = spec["full_check"]
            row: Dict[str, Any] = {"skill": f"{skill}/{action}",
                                   "input": os.path.basename(spec["input"]),
                                   "expect_ok": expect_ok}
            ok = True
            notes: List[str] = []

            if self.HAS_EXTRA:
                result, exit_code = self.run_subprocess_step(
                    skill, action, spec["input"], spec["extra"])
            else:
                result, exit_code = self.run_subprocess_step(
                    skill, action, spec["input"])
            if result is None:
                ok = False
                notes.append("无 __AGENT_RESULT__ 输出")
                row.update({"ok": False, "notes": notes})
                rows.append(row)
                failed += 1
                continue

            try:
                with open(spec["input"], encoding="utf-8") as f:
                    input_data = json.load(f)
            except (OSError, ValueError) as e:
                ok = False
                notes.append(f"夹具不可读：{e}")
                input_data = None
            if input_data is not None:
                vi = self.CONTRACTS.validate_input(skill, action, input_data)
                if full_check and not vi["ok"]:
                    ok = False
                    notes.append(f"契约输入不合规：{vi['errors']}")
                vo = self.CONTRACTS.validate_output(skill, action, result)
                if not vo["ok"]:
                    ok = False
                    notes.append(f"契约输出不合规：{vo['errors']}")

            rv = self.REVIEW.review_packet({"skill": skill, "action": action,
                                            "result": result})
            if full_check and self._review_failed(rv):
                ok = False
                notes.append(self._review_note(rv))

            if bool(result.get("ok")) != expect_ok:
                ok = False
                notes.append(f"ok={result.get('ok')} 与 expect_ok={expect_ok} 不符")
            want_exit = 0 if expect_ok else 1
            if exit_code != want_exit:
                ok = False
                notes.append(f"exit={exit_code} 应为 {want_exit}")

            extra_fields: Dict[str, Any] = {"ok": ok,
                                            "result_ok": bool(result.get("ok")),
                                            "exit": exit_code}
            if self.ROW_VERDICT:
                extra_fields["verdict"] = result.get("verdict")
            extra_fields["notes"] = notes
            row.update(extra_fields)
            if ok:
                passed += 1
            else:
                failed += 1
            rows.append(row)

        total = len(rows)
        ok_all = self.passes(passed, total, failed)
        return {"ok": ok_all,
                "matrix": rows,
                "total": total,
                "passed": passed,
                "failed": failed,
                "verdict": "PASS" if ok_all else "FAIL",
                "next": "闭环矩阵全绿，可交付" if ok_all
                        else "存在红行：按 notes 修复后重跑"}

    def cli_matrix(self) -> int:
        out = self.run_matrix()
        for row in out["matrix"]:
            prefix = "[OK]" if row["ok"] else "[XX]"
            if self.CLI_FIELD == "exit":
                tail = f"ok={row.get('result_ok')} exit={row.get('exit')}"
            else:
                tail = f"ok={row.get('result_ok')} verdict={row.get('verdict')}"
            print(f"{prefix} {row['skill']:<{self.SKILL_WIDTH}} "
                  f"{row['input']:<{self.INPUT_WIDTH}} {tail}")
            for n in row.get("notes", []):
                print(f"    - {n}")
        print(f"\ntotal={out['total']} passed={out['passed']} failed={out['failed']} "
              f"verdict={out['verdict']}")
        return 0 if out["ok"] else 1

    # ------------------------------------------------------------------ #
    # envelope 形态（r04）
    # ------------------------------------------------------------------ #
    def run_cli_envelope(self, skill: str, action: str, input_path: str,
                         extra: List[str]) -> Dict[str, Any]:
        cmd = [sys.executable, os.path.join(self.HERE, "agent.py"), skill, action,
               "--input", input_path] + list(extra)
        cp = subprocess.run(cmd, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", cwd=self.HERE)
        for line in (cp.stdout or "").splitlines():
            if line.startswith("__AGENT_RESULT__ "):
                return {"exit_code": cp.returncode,
                        "result": json.loads(line[len("__AGENT_RESULT__ "):])}
        return {"exit_code": cp.returncode, "result": None,
                "stdout": cp.stdout, "stderr": cp.stderr}

    def run_envelope(self) -> Dict[str, Any]:
        checks: List[Dict[str, Any]] = []
        rows: List[Dict[str, Any]] = []
        for spec in self.MATRIX:
            skill, action = spec["skill"], spec["action"]
            r = self.run_cli_envelope(skill, action, spec["input"], spec["extra"])
            row: Dict[str, Any] = {"skill": skill, "action": action}
            result = r.get("result")
            if result is None:
                row.update({"ok": False, "stage": "run",
                            "error": (r.get("stderr") or r.get("stdout") or "")[:200]})
                rows.append(row)
                checks.append(self.COMMON.ck(
                    False, f"{skill}/{action} 运行失败（无 __AGENT_RESULT__）",
                    f"loop:{skill}:{action}", "CRITICAL"))
                continue
            input_data = self.COMMON.load_json(spec["input"])
            iv = self.CONTRACTS.validate_input(skill, action, input_data)
            ov = self.CONTRACTS.validate_output(skill, action, result)
            rp = self.REVIEW.review_packet({"skill": skill, "action": action,
                                            "result": result})
            ok_expected = bool(result.get("ok")) == spec["expect_ok"]
            exit_ok = (r["exit_code"] == 0) == spec["expect_ok"]
            passed = iv["ok"] and ov["ok"] and rp["ok"] and ok_expected and exit_ok
            row.update({"ok": passed,
                        "contract_input": iv["ok"], "contract_output": ov["ok"],
                        "review": rp["ok"],
                        "review_category": rp.get("failure_category"),
                        "result_ok": result.get("ok"),
                        "expect_ok": spec["expect_ok"],
                        "exit_code": r["exit_code"]})
            rows.append(row)
            if not iv["ok"]:
                checks.append(self.COMMON.ck(
                    False, f"{skill}/{action} 输入契约不过：{iv['errors']}",
                    f"loop:{skill}:{action}", "CRITICAL"))
            if not ov["ok"]:
                checks.append(self.COMMON.ck(
                    False, f"{skill}/{action} 输出契约不过：{ov['errors']}",
                    f"loop:{skill}:{action}", "CRITICAL"))
            if not rp["ok"]:
                checks.append(self.COMMON.ck(
                    False, f"{skill}/{action} 对抗评审不过：{rp.get('failure_category')}",
                    f"loop:{skill}:{action}", "CRITICAL"))
            if not ok_expected or not exit_ok:
                checks.append(self.COMMON.ck(
                    False, f"{skill}/{action} ok 语义不符"
                           f"（result.ok={result.get('ok')} expect={spec['expect_ok']}"
                           f" exit={r['exit_code']}）",
                    f"loop:{skill}:{action}", "CRITICAL"))
            if passed:
                checks.append(self.COMMON.ck(
                    True, f"{skill}/{action} 闭环通过", f"loop:{skill}:{action}"))
        ok_all = bool(rows) and all(x["ok"] for x in rows)
        out = self.COMMON.result(
            checks,
            matrix=rows,
            total=len(rows),
            passed=sum(1 for x in rows if x.get("ok")),
            failed=sum(1 for x in rows if not x.get("ok")),
            verdict="PASS" if ok_all else "FAIL",
            next="闭环矩阵全绿" if ok_all else "闭环矩阵存在红项：逐条修复后重跑")
        out["ok"] = out["ok"] and ok_all
        return out

    # ------------------------------------------------------------------ #
    # actions 形态（r02）
    # ------------------------------------------------------------------ #
    def run_actions(self) -> Dict[str, Any]:
        rows: List[Dict[str, Any]] = []
        contract_pass = 0
        review_pass = 0
        run_pass = 0
        for skill, action, fn, fixture, expect_ok in self.ACTIONS:
            path = os.path.join(self.HERE, "examples", fixture)
            data = self.COMMON.load_json(path)
            result = fn(data)
            errs = self.CONTRACTS.validate_output(skill, action, result)
            packet = {"skill": skill, "action": action, "input": data,
                      "result": result}
            rev = self.REVIEW.review_packet(packet)
            run_ok = result.get("ok") == expect_ok
            if run_ok:
                run_pass += 1
            if not errs:
                contract_pass += 1
            if rev.get("verdict") == "PASS":
                review_pass += 1
            rows.append({"skill": skill, "action": action,
                         "run": "PASS" if run_ok else "FAIL",
                         "contract": "PASS" if not errs else "FAIL",
                         "review": rev.get("verdict"),
                         "ok": result.get("ok"), "expected_ok": expect_ok})
        total = len(self.ACTIONS)
        ok_all = (run_pass == total and contract_pass == total
                  and review_pass == total)
        return {"ok": ok_all, "total": total, "run_pass": run_pass,
                "contract_pass": contract_pass, "review_pass": review_pass,
                "matrix": rows,
                "verdict": ("全部动作跑通 + 契约通过 + 评审全绿"
                            if ok_all else "存在断点，按矩阵修复")}

    # ------------------------------------------------------------------ #
    # round_loop 形态（r03）
    # ------------------------------------------------------------------ #
    def cli_step(self, skill: str, action: str, input_path: str):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        p = subprocess.run([sys.executable, self.TOOL, skill, action,
                            "--input", input_path],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env, timeout=self.TIMEOUT)
        for line in (p.stdout or "").splitlines():
            if line.startswith(self.RESULT_MARK):
                return json.loads(line[len(self.RESULT_MARK):])
        return None

    def verify_once(self, skill: str, action: str) -> tuple:
        fx = os.path.join(self.EX_DIR, f"{skill}_{action}.json")
        if not os.path.exists(fx):
            return False, [f"夹具缺失 {fx}"]
        notes = []
        with open(fx, encoding="utf-8") as f:
            data = json.load(f)
        errs = self.COMMON.validate_schema(
            data, self.CONTRACTS.CONTRACTS[skill][action])
        if errs:
            return False, [f"契约违规 {errs[:2]}"]
        notes.append("契约 OK")
        out = self.cli_step(skill, action, fx)
        if out is None:
            return False, ["CLI 崩溃"]
        notes.append("CLI OK")
        if "ok" not in out or not isinstance(out.get("checks"), list):
            return False, ["输出结构缺失"]
        for ch in out["checks"]:
            for k in self.REQUIRED_CHECKS:
                if k not in ch:
                    return False, [f"检查项缺 {k}"]
        notes.append(f"结构 OK（{len(out['checks'])} 检查项）")
        text = json.dumps(out, ensure_ascii=False)
        if not any(ch.isdigit() for ch in text):
            return False, ["输出缺量化事实"]
        if not out.get("next"):
            return False, ["输出缺 next 行动位"]
        notes.append("评审门 OK")
        return True, notes

    def run_loop(self, max_rounds: int = 3) -> bool:
        pending = list(self.ACTIONS)
        for rnd in range(1, max_rounds + 1):
            failed = []
            for skill, action in pending:
                ok, notes = self.verify_once(skill, action)
                mark = "PASS" if ok else "FAIL"
                print(f"  {mark} {skill}.{action} — {'; '.join(notes)}")
                if not ok:
                    failed.append((skill, action))
            if not failed:
                print(f"verify_loop 全绿（{len(self.ACTIONS)} 动作×契约×评审）"
                      f" @ round {rnd}")
                return True
            pending = failed
        print(f"verify_loop 仍有 {len(pending)} 动作红：{pending}")
        return False

    # ------------------------------------------------------------------ #
    # plan 形态（r06）
    # ------------------------------------------------------------------ #
    def run_plan_step(self, argv):
        r = subprocess.run([sys.executable, os.path.join(self.HERE, "agent.py"),
                            *argv],
                           cwd=self.HERE, capture_output=True, text=True,
                           encoding="utf-8")
        return r.returncode, r.stdout, r.stderr

    @staticmethod
    def extract_result(stdout):
        marker = "__AGENT_RESULT__"
        i = stdout.find(marker)
        if i == -1:
            return None
        s = stdout[i + len(marker):].strip()
        try:
            return json.loads(s)
        except Exception:
            a, b = s.find("{"), s.rfind("}")
            return json.loads(s[a:b + 1]) if a != -1 and b != -1 else None

    def run_plan_rows(self, plan):
        rows = []
        for skill, action, argv, data_ref in plan:
            rc, out, err = self.run_plan_step(argv)
            result = self.extract_result(out)
            if result is None:
                rows.append({"skill": skill, "action": action, "ran": False,
                             "exit_code": rc, "error": "no __AGENT_RESULT__",
                             "contract_ok": False, "review_verdict": "N/A"})
                continue
            cok = self.CONTRACTS.validate_output(skill, action, result)["ok"]
            rev = self.REVIEW.review_packet(
                {"skill": skill, "action": action, "result": result,
                 "data_ref": data_ref},
                check_value_utility=(skill, action) not in self.META_ACTIONS)
            rows.append({"skill": skill, "action": action, "ran": True,
                         "exit_code": rc, "contract_ok": cok,
                         "review_verdict": rev["verdict"],
                         "failure_category": rev.get("failure_category"),
                         "issue_count": len(rev.get("issues", []))})
        return rows

    def main_plan(self, prepare, build_plan) -> int:
        ap = argparse.ArgumentParser()
        ap.add_argument("--json", action="store_true")
        args = ap.parse_args()

        d = prepare()
        plan = build_plan(d)
        rows = self.run_plan_rows(plan)

        passed = [r for r in rows
                  if r.get("contract_ok") and r.get("review_verdict") == "PASS"]
        failed = [r for r in rows if r not in passed]

        summary = {
            "total": len(rows),
            "passed": len(passed),
            "failed": len(failed),
            "rows": rows,
            "failed_detail": failed,
        }

        if args.json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
            return 0 if not failed else 1

        print(f"== {self.TITLE} ==")
        for r in rows:
            mark = ("PASS" if (r.get("contract_ok")
                               and r.get("review_verdict") == "PASS") else "FAIL")
            cat = r.get("failure_category") or ""
            err = r.get("error") or ""
            print(f"  [{mark}] {r['skill']}/{r['action']}"
                  f"  contract={'OK' if r.get('contract_ok') else 'X'}"
                  f"  review={r.get('review_verdict')}"
                  f"  issues={r.get('issue_count', 0)}"
                  + (f"  cat={cat}" if cat else "")
                  + (f"  ERR={err}" if err else ""))

        print("\n================ 闭环汇总 ================")
        print(f"  PASS {len(passed)} / {len(rows)}")
        if failed:
            print("  未闭环的动作：")
            for r in failed:
                print(f"    - {r['skill']}/{r['action']}"
                      f"  contract={'OK' if r.get('contract_ok') else 'FAIL'}"
                      f"  review={r.get('review_verdict')}"
                      f"  cat={r.get('failure_category') or r.get('error')}")
            return 1
        print("  ALL CLOSED-LOOP GREEN")
        return 0
