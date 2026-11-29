# -*- coding: utf-8 -*-
"""L11 共享自演进执行器内核（AutoEvolveCore）。

收敛来源：17 个角色的 `auto_evolve_runner.py`（合计 7969 行、最高相似度 0.966）。
它们共享同一套物理语义：

    - 10 层阶梯元模型（Round 1..10 / SOP 三批次 Stage 1..3）的轮次推进与中断；
    - 每轮五步闭环：穿透体检 → 标杆对齐 → 架构跃迁 → 物理工件验收 → 双轨回归；
    - 引擎模块装配、物理工件存在性检查、CLI 探针实跑（超时 / 编码 / 返回码）；
    - 双轨零破坏回归门禁（run_tests.py + 演进集成套件）；
    - 状态机 JSON 读写（初始态 / 合并 / 校验 / 原子写 / updated_at）；
    - 轮次记录与历史、看板输出、CLI 参数入口。

设计约定（与 `shared/engines/telemetry_watchdog.TelemetryCore` 一致）：
    - 公共语义全部以 `_` 开头的方法或模块级工具函数提供；
    - 角色差异通过 `AutoEvolveCore(...)` 构造参数与 `RoundFlow(...)` 表达，
      默认值与原实现逐字一致；
    - 角色文件只保留原类名、原函数名、构造签名与领域数据（EVOLUTION_STAGES 等）。
"""
from __future__ import annotations

import copy
import datetime
import hashlib
import json
import os
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

from core.base.workspace import role_workspace

_NOW = object()
# 公开哨兵：角色初始状态里用 NOW 表示“生成时取当前时间”
NOW = _NOW


# --------------------------------------------------------------------------- #
# 运行时引导 / 通用文件工具
# --------------------------------------------------------------------------- #
def reconfigure_stdio(errors: Optional[str] = None) -> None:
    """Windows 终端 Unicode 编码安全防御（等价于各角色原实现）。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                if errors:
                    stream.reconfigure(encoding="utf-8", errors=errors)
                else:
                    stream.reconfigure(encoding="utf-8")
            except Exception:  # noqa: BLE001 - 终端不支持时静默跳过
                pass


def bootstrap(module_file: str, errors: Optional[str] = None,
              with_repo: bool = True) -> Tuple[str, str, str]:
    """把角色目录 / 团队根 / 仓库根注入 sys.path，并修正 stdio 编码。

    返回 (HERE, AGENTS, REPO_ROOT)，等价于各角色文件开头的引导段。
    """
    here = os.path.dirname(os.path.abspath(module_file))
    agents = os.path.dirname(here)
    repo_root = os.path.dirname(agents)
    paths = (here, agents, repo_root) if with_repo else (here, agents)
    for path in paths:
        if path not in sys.path:
            sys.path.insert(0, path)
    reconfigure_stdio(errors=errors)
    return here, agents, repo_root


def role_paths(here: str, state_name: str = "evolution_state.json"
               ) -> Tuple[str, str]:
    """角色产物目录与状态机文件（与原实现的 WS / STATE_FILE 一致）。"""
    ws = os.path.join(role_workspace(here))
    return ws, os.path.join(ws, state_name)


def now_iso(timespec: Optional[str] = None) -> str:
    now = datetime.datetime.now()
    return now.isoformat() if timespec is None else now.isoformat(timespec=timespec)


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: str, payload: Any) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)


def read_json(path: str) -> Optional[Any]:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:  # noqa: BLE001 - 缺失 / 损坏一律回落 None（旧语义）
        return None


def file_entry(path: str, base: str) -> Dict[str, Any]:
    rel = os.path.relpath(path, base).replace("\\", "/")
    return {"path": rel, "bytes": os.path.getsize(path), "sha256": sha256_file(path)}


def default_state(schema: Dict[str, Any]) -> Dict[str, Any]:
    """按 schema 生成初始状态；`_NOW` 哨兵替换为当前 ISO 时间戳。

    可变默认值一律深拷贝，避免多轮之间共享同一 list/dict。
    """
    out: Dict[str, Any] = {}
    for key, value in schema.items():
        if value is _NOW:
            out[key] = datetime.datetime.now().isoformat()
        elif isinstance(value, (dict, list, set)):
            out[key] = copy.deepcopy(value)
        else:
            out[key] = value
    return out


# --------------------------------------------------------------------------- #
# 单轮执行消息模板（默认值 = r14/r15/r16 的公开语义）
# --------------------------------------------------------------------------- #
class RoundFlow:
    """一轮五步闭环的输出文案与状态机写入策略（角色可逐项覆盖）。"""

    def __init__(self, **overrides: Any) -> None:
        self.width = 80
        self.char = "="
        self.banner_lines = (
            "🚀 [AUTO-EVOLVE] 正在启动第 {round:02d} / 10 轮升级演进...",
            "   阶梯定位: {layer} - {name}",
            "   开源对标: {bench}",
        )
        self.range_check = True
        self.limit_error = "[ERROR] 轮次超限: {round} (有效范围 1~10)"

        self.audit_caption = "\n[步骤 1: 穿透体检 (Reality Audit)]"
        self.audit_label = "   病灶扫描: "
        self.bench_caption = "\n[步骤 2: 标杆对齐 (Benchmark Sourcing)]"
        self.bench_label = "   参考项目: "

        self.upgrade_mode = "none"          # none | import
        self.upgrade_caption = "\n[步骤 3: 架构跃迁 (Architectural Upgrade)]"
        self.import_ok = "   ✅ 核心引擎已成功装配: {module}"
        self.import_fail = "   ❌ 引擎加载失败: {module}, 错误: {error}"

        self.artifact_placement = "step3"    # step3 | step4
        self.artifact_missing = "   ❌ 关键物理工件缺失: {artifact}"
        self.artifact_ok = "   ✅ 关键物理工件存在: {artifact}"

        self.cli_caption = "\n[步骤 4: 物理工件生成与校验 (Physical Artifact Validation)]"
        self.cli_cmd_label = None           # 例如 "   执行探针: {cmd}"
        self.cli_fail_mode = "both"         # both | either | stderr_only | sliced
        self.cli_fail = "   ❌ CLI 验证探针执行失败:\n{out}\n{err}"
        self.cli_ok_mode = "fixed"          # fixed | head100 | head140 | head160 | with_cmd | tail3
        self.cli_ok = "   ✅ CLI 验证探针实跑成功，物理工件符合预期。"
        self.cli_tail_prefix = "      "
        self.accept_marker = None

        self.regression_caption = ("\n[步骤 5: 双轨零破坏回归门禁 "
                                   "(Dual Zero-Regression Gate)]")
        self.regression_fail = "   ❌ 双轨回归门禁未通过，演进阻断！"
        self.regression_ok = ("   ✅ 双轨回归门禁 100% 通过 "
                              "(原基准测试 + 演进集成测试 全绿)！")

        self.record_mode = "r14"             # r01 | r08 | r09 | r10 | r11 | r12 | r13 | r14
        self.state_mode = "r14"
        self.final = ("\n🎉 [第 {round:02d} 轮演进打卡成功] "
                      "状态机已落盘至 workspace/evolution_state.json")
        self.final_extra: Tuple[str, ...] = ()
        self.sleep_after = 0.0

        for key, value in overrides.items():
            setattr(self, key, value)


# --------------------------------------------------------------------------- #
# 共享执行器
# --------------------------------------------------------------------------- #
class AutoEvolveCore:
    """参数化自演进内核：路径 / 状态机 / 子进程 / 双轨门禁 / 五步闭环。"""

    def __init__(
        self,
        *,
        role: str,
        here: str,
        state_file: str,
        stages: List[Dict[str, Any]],
        empty_state: Dict[str, Any],
        max_rounds: Optional[int] = None,
        stage_lookup: str = "index",
        load_mode: str = "plain",
        load_validate=None,
        load_isfile: bool = False,
        normalize=None,
        save_makedirs: bool = True,
        save_atomic: bool = False,
        save_newline: bool = False,
        save_updated_at: bool = False,
        save_before=None,
        save_indent: int = 2,
        cmd_mode: str = "tuple",
        cmd_timeout: Optional[int] = None,
        cmd_errors: Optional[str] = None,
        cmd_extra_env: Optional[Dict[str, str]] = None,
        cmd_catch_timeout: bool = False,
        cmd_timeout_fmt: Optional[str] = None,
        regression: str = "pytest",
        regression_baseline_any: Tuple[str, ...] = ("全绿", "通过"),
    ) -> None:
        self.role = role
        self.here = here
        self.state_file = state_file
        self.stages = stages
        self.empty_schema = empty_state
        self.max_rounds = max_rounds if max_rounds is not None else len(stages)
        self.stage_lookup = stage_lookup
        self.load_mode = load_mode
        self.load_validate = load_validate
        self.load_isfile = load_isfile
        self.normalize = normalize
        self.save_makedirs = save_makedirs
        self.save_atomic = save_atomic
        self.save_newline = save_newline
        self.save_updated_at = save_updated_at
        self.save_before = save_before
        self.save_indent = save_indent
        self.cmd_mode = cmd_mode
        self.cmd_timeout = cmd_timeout
        self.cmd_errors = cmd_errors
        self.cmd_extra_env = cmd_extra_env or {}
        self.cmd_catch_timeout = cmd_catch_timeout
        self.cmd_timeout_fmt = cmd_timeout_fmt
        self.regression = regression
        self.regression_baseline_any = regression_baseline_any

    # ------------------------------------------------------------------ #
    # 状态机
    # ------------------------------------------------------------------ #
    def empty_state(self) -> Dict[str, Any]:
        return default_state(self.empty_schema)

    def load_state(self, path: Optional[str] = None) -> Dict[str, Any]:
        path = path or self.state_file
        present = os.path.isfile(path) if self.load_isfile else os.path.exists(path)
        if present:
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if self.normalize is not None:
                    return self.normalize(data)
                if self.load_validate is not None and not self.load_validate(data):
                    return self.empty_state()
                if self.load_mode == "merge":
                    for key, value in self.empty_state().items():
                        data.setdefault(key, value)
                return data
            except Exception:  # noqa: BLE001 - 旧实现一律吞掉读取异常
                pass
        return self.empty_state()

    def save_state(self, state: Dict[str, Any], path: Optional[str] = None) -> None:
        path = path or self.state_file
        if self.save_before is not None:
            self.save_before(state)
        if self.save_updated_at:
            state["updated_at"] = (self.save_updated_at()
                                   if callable(self.save_updated_at) else now_iso())
        payload = json.dumps(state, ensure_ascii=False, indent=self.save_indent)
        if self.save_makedirs:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        if self.save_atomic:
            tmp = f"{path}.tmp_{os.getpid()}"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.replace(tmp, path)
            return
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(payload)
            if self.save_newline:
                fh.write("\n")

    # ------------------------------------------------------------------ #
    # 子进程
    # ------------------------------------------------------------------ #
    def run_cmd(self, argv: List[str], timeout: Optional[int] = None) -> Any:
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        env.update(self.cmd_extra_env)
        kwargs: Dict[str, Any] = {"cwd": self.here, "capture_output": True,
                                  "text": True, "encoding": "utf-8", "env": env}
        if self.cmd_errors:
            kwargs["errors"] = self.cmd_errors
        limit = self.cmd_timeout if timeout is None else timeout
        if limit is not None:
            kwargs["timeout"] = limit
        started = time.time()
        try:
            proc = subprocess.run(argv, **kwargs)
        except subprocess.TimeoutExpired:
            if self.cmd_mode == "dict":
                return {"argv": argv, "returncode": 124, "stdout": "",
                        "stderr": f"timeout after {limit}s",
                        "duration_sec": round(time.time() - started, 3)}
            message = (self.cmd_timeout_fmt or "探针超时 {timeout}s: {argv}").format(
                timeout=limit, argv=" ".join(argv))
            return 124, "", message
        if self.cmd_mode == "dict":
            return {"argv": argv, "returncode": proc.returncode,
                    "stdout": proc.stdout or "", "stderr": proc.stderr or "",
                    "duration_sec": round(time.time() - started, 3)}
        return proc.returncode, proc.stdout or "", proc.stderr or ""

    # ------------------------------------------------------------------ #
    # 双轨零破坏回归门禁
    # ------------------------------------------------------------------ #
    def dual_regression(self) -> Any:
        if self.regression == "tests_only":
            rc, out, _err = self.run_cmd([sys.executable, "run_tests.py"])
            return rc == 0 and "全绿" in out

        if self.regression == "tuple":
            rc, out, err = self.run_cmd([sys.executable, "run_tests.py"])
            total = ""
            for line in out.splitlines():
                if "PASS " in line and "/" in line:
                    total = line.strip()
            return rc == 0 and "ALL GREEN" in out, total, err

        if self.regression == "all_green_suite":
            rc1, out1, err1 = self.run_cmd([sys.executable, "run_tests.py"])
            if rc1 != 0 or "ALL GREEN" not in out1:
                print(f"[REGRESSION FAIL] 基准测试失败 rc={rc1}\n"
                      f"{out1[-500:]}\n{err1[-300:]}")
                return False
            rc2, out2, err2 = self.run_cmd([sys.executable, "test_evolution_suite.py"])
            if rc2 != 0:
                print(f"[REGRESSION FAIL] 演进集成套件失败 rc={rc2}\n"
                      f"{out2[-500:]}\n{err2[-300:]}")
                return False
            return True

        # 默认：run_tests.py（全绿/通过）+ pytest tests（passed）
        rc_base, out_base, err_base = self.run_cmd([sys.executable, "run_tests.py"])
        if rc_base != 0 or not any(
                needle in out_base for needle in self.regression_baseline_any):
            print(f"[REGRESSION FAIL] 基准测试未通过:\n{out_base}\n{err_base}")
            return False
        rc_py, out_py, err_py = self.run_cmd(
            [sys.executable, "-m", "pytest", "tests"])
        if rc_py != 0 or "passed" not in out_py:
            print(f"[REGRESSION FAIL] pytest 测试未通过:\n{out_py}\n{err_py}")
            return False
        return True

    # ------------------------------------------------------------------ #
    # 轮次元数据
    # ------------------------------------------------------------------ #
    def stage_for(self, round_num: int) -> Optional[Dict[str, Any]]:
        if self.stage_lookup == "round":
            return next((s for s in self.stages if s["round"] == round_num), None)
        if 1 <= round_num <= len(self.stages):
            return self.stages[round_num - 1]
        return None

    # ------------------------------------------------------------------ #
    # 一轮五步闭环
    # ------------------------------------------------------------------ #
    def run_round(self, round_num: int, flow: RoundFlow) -> bool:
        stage = self.stage_for(round_num)
        if flow.range_check and not (1 <= round_num <= self.max_rounds):
            print(flow.limit_error.format(round=round_num))
            return False
        if stage is None:
            print(flow.limit_error.format(round=round_num))
            return False

        t0 = time.time()
        print("\n" + flow.char * flow.width)
        for line in flow.banner_lines:
            print(line.format(round=round_num, layer=stage["layer"],
                              name=stage["name"], bench=stage["bench"]))
        print(flow.char * flow.width)

        print(flow.audit_caption)
        print(flow.audit_label + stage["audit"])
        print(flow.bench_caption)
        print(flow.bench_label + stage["bench"])

        print(flow.upgrade_caption)
        if flow.upgrade_mode == "import":
            module_name = stage["engine_module"]
            try:
                __import__(module_name)
                print(flow.import_ok.format(module=module_name))
            except ImportError as exc:
                print(flow.import_fail.format(module=module_name, error=exc))
                return False

        if flow.artifact_placement == "step3":
            if not self._check_artifact(stage, flow):
                return False

        if flow.cli_caption:
            print(flow.cli_caption)
        if flow.artifact_placement == "step4":
            if not self._check_artifact(stage, flow):
                return False
        if flow.cli_cmd_label:
            print(flow.cli_cmd_label.format(
                cmd=" ".join(stage["verify_cmd"])))

        rc, out, err = self.run_cmd(stage["verify_cmd"])
        if flow.accept_marker and rc != 0 and flow.accept_marker in out:
            rc = 0
        if rc != 0:
            self._print_cli_failure(rc, out, err, flow)
            return False
        self._print_cli_success(out, stage, flow)

        print(flow.regression_caption)
        if not self.dual_regression():
            print(flow.regression_fail)
            return False
        print(flow.regression_ok)

        record = self._build_record(stage, round_num, flow.record_mode, t0)
        state = self.load_state()
        self._apply_state(state, stage, round_num, flow.state_mode)
        state["round_history"].append(record)
        self.save_state(state)

        elapsed_sec = round(time.time() - t0, 2)
        duration_ms = round((time.time() - t0) * 1000, 2)
        fmt = {"round": round_num, "state_file": self.state_file,
               "elapsed_sec": elapsed_sec, "duration_ms": duration_ms}
        print(flow.final.format(**fmt))
        for extra in flow.final_extra:
            print(extra.format(**fmt))
        if flow.sleep_after:
            time.sleep(flow.sleep_after)
        return True

    # ------------------------------------------------------------------ #
    # 轮内工具
    # ------------------------------------------------------------------ #
    def _check_artifact(self, stage: Dict[str, Any], flow: RoundFlow) -> bool:
        expected = os.path.join(self.here, stage["artifact_expected"])
        if not os.path.exists(expected):
            print(flow.artifact_missing.format(artifact=stage["artifact_expected"]))
            return False
        print(flow.artifact_ok.format(artifact=stage["artifact_expected"]))
        return True

    @staticmethod
    def _print_cli_failure(rc: int, out: str, err: str, flow: RoundFlow) -> None:
        if flow.cli_fail_mode == "sliced":
            print(f"   ❌ 物理探针执行失败! rc={rc}")
            if out:
                print(f"   STDOUT: {out[:300]}")
            if err:
                print(f"   STDERR: {err[:300]}")
            return
        if flow.cli_fail_mode == "either":
            print(flow.cli_fail.format(rc=rc, either=(err or out)))
            return
        if flow.cli_fail_mode == "stderr_only":
            print(flow.cli_fail.format(rc=rc, err=err))
            return
        # both / labeled
        print(flow.cli_fail.format(rc=rc, out=out, err=err))

    @staticmethod
    def _print_cli_success(out: str, stage: Dict[str, Any],
                           flow: RoundFlow) -> None:
        mode = flow.cli_ok_mode
        if mode == "head100":
            print(flow.cli_ok.format(out=out.strip()[:100]))
        elif mode == "head140":
            print(flow.cli_ok.format(out=out.strip()[:140]))
        elif mode == "head160":
            print(flow.cli_ok.format(out=out.strip()[:160]))
        elif mode == "with_cmd":
            print(flow.cli_ok.format(cmd=" ".join(stage["verify_cmd"])))
        elif mode == "tail3":
            print(flow.cli_ok)
            for line in out.strip().splitlines()[-3:]:
                print(flow.cli_tail_prefix + line)
        else:
            print(flow.cli_ok)

    @staticmethod
    def _build_record(stage: Dict[str, Any], round_num: int, mode: str,
                      started: float) -> Dict[str, Any]:
        stamp = datetime.datetime.now().isoformat()
        if mode == "r01":
            return {"round": round_num, "layer": stage["layer"],
                    "name": stage["name"], "timestamp": stamp,
                    "duration_ms": round((time.time() - started) * 1000, 2),
                    "artifact": stage["artifact_expected"],
                    "regression_status": "ALL_GREEN_100_PASS"}
        if mode == "r10":
            return {"round": round_num, "stage_batch": stage["stage_batch"],
                    "layer": stage["layer"], "name": stage["name"],
                    "bench": stage["bench"],
                    "elapsed_sec": round(time.time() - started, 2),
                    "completed_at": stamp, "status": "PASSED"}
        if mode in ("r08", "r09"):
            return {"round": round_num, "layer": stage["layer"],
                    "name": stage["name"], "bench": stage["bench"],
                    "artifact": stage["artifact_expected"],
                    "timestamp": stamp,
                    "elapsed_sec": round(time.time() - started, 2),
                    "status": "PASS"}
        if mode in ("r11", "r12"):
            return {"round": round_num, "layer": stage["layer"],
                    "name": stage["name"], "bench": stage["bench"],
                    "completed_at": stamp, "status": "PASSED"}
        if mode == "r13":
            return {"round": round_num, "layer": stage["layer"],
                    "name": stage["name"], "completed_at": stamp,
                    "regression_verdict": "PASS"}
        # r14 / r15 / r16
        return {"round": round_num, "layer": stage["layer"],
                "name": stage["name"], "timestamp": stamp, "verdict": "PASS"}

    def _apply_state(self, state: Dict[str, Any], stage: Dict[str, Any],
                     round_num: int, mode: str) -> None:
        if mode == "r01":
            state["current_round"] = round_num
            if round_num not in state["completed_rounds"]:
                state["completed_rounds"].append(round_num)
            state["completed_rounds"].sort()
            return
        if mode in ("r08", "r09"):
            if round_num not in state["completed_rounds"]:
                state["completed_rounds"].append(round_num)
            state["current_round"] = max(state.get("current_round", 0), round_num)
            return
        if mode == "r10":
            state["current_round"] = round_num
            if round_num not in state["completed_rounds"]:
                state["completed_rounds"].append(round_num)
            batch_rounds = [s["round"] for s in self.stages
                            if s.get("stage_batch") == stage.get("stage_batch")]
            if all(r in state["completed_rounds"] for r in batch_rounds):
                if stage["stage_batch"] not in state["completed_stages"]:
                    state["completed_stages"].append(stage["stage_batch"])
            return
        if mode == "r11":
            state["current_round"] = round_num
            if round_num not in state["completed_rounds"]:
                state["completed_rounds"].append(round_num)
            return
        if mode == "r12":
            state["current_round"] = round_num
            if round_num not in state.get("completed_rounds", []):
                state.setdefault("completed_rounds", []).append(round_num)
            state["rounds_completed"] = len(state["completed_rounds"])
            state["stage"] = 1 if round_num <= 3 else (2 if round_num <= 6 else 3)
            state["status"] = ("ALL_GREEN" if state["rounds_completed"] >= 10
                               else "IN_PROGRESS")
            return
        if mode == "r13":
            if round_num not in state.get("completed_rounds", []):
                state.setdefault("completed_rounds", []).append(round_num)
                state["completed_rounds"].sort()
            state["current_round"] = round_num
            state["rounds_completed"] = len(state["completed_rounds"])
            if state["rounds_completed"] >= 10:
                state["stage"], state["status"] = 3, "ALL_GREEN"
            elif state["rounds_completed"] >= 6:
                state["stage"], state["status"] = 3, "STAGE_2_COMPLETED"
            elif state["rounds_completed"] >= 3:
                state["stage"], state["status"] = 2, "STAGE_1_COMPLETED"
            else:
                state["stage"], state["status"] = 1, "STAGE_1_IN_PROGRESS"
            return
        # r14 / r15 / r16
        if round_num not in state["completed_rounds"]:
            state["completed_rounds"].append(round_num)
            state["completed_rounds"].sort()
        state["rounds_completed"] = len(state["completed_rounds"])
        state["current_round"] = round_num
        state["stage"] = 1 if round_num <= 3 else (2 if round_num <= 6 else 3)
        state["status"] = ("ALL_GREEN" if len(state["completed_rounds"]) == 10
                           else "IN_PROGRESS")
