#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""auto_evolve_runner.py - R08 蛙建成 · 十轮渐进式演进物理调度执行器。

共享实现：`shared/engines/auto_evolve_runner.AutoEvolveCore`（本文件仅保留该角色领域数据与薄适配）。
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from typing import Any, Dict, List, Optional

from core.base.workspace import role_workspace
from shared.engines.auto_evolve_runner import (
    NOW,
    AutoEvolveCore,
    RoundFlow,
    bootstrap,
)

HERE, AGENTS, REPO_ROOT = bootstrap(__file__)
WS = os.path.join(role_workspace(HERE))
STATE_FILE = os.path.join(WS, "evolution_state.json")

# 10 轮阶梯元模型定义（特化于 R08 产品实现官 / MVP / 原型架构）
EVOLUTION_STAGES = [
    {
        "round": 1,
        "layer": "L01",
        "name": "工具实体层 (Real Sandbox & Code AST Verification Layer)",
        "audit": "检查代码是否只吐 Markdown 或静态字典；对标 WebContainer/E2B 构建真实 HTML 语义解析、AST 审计与沙箱可运行性探测。",
        "bench": "WebContainer / E2B / Playwright (Stars > 15k)",
        "engine_module": "engines.runtime_engine",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "probe"],
        "artifact_expected": "engines/runtime_engine.py",
    },
    {
        "round": 2,
        "layer": "L02",
        "name": "意图解构层 (Intent Decompiler & Agile Delivery DAG)",
        "audit": "检查复杂 PRD 需求解构；对标 DSPy/Ray DAG 编译为包含切片、脚手架、页面、组件、QA 的 Kahn 拓扑 DAG 与工时估算。",
        "bench": "DSPy / Ray DAG (Stars > 25k)",
        "engine_module": "engines.intent_compiler",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "decompile", "--query", "实现一个AI写作助手落地页，需要收集用户邮箱并支持移动端"],
        "artifact_expected": "engines/intent_compiler.py",
    },
    {
        "round": 3,
        "layer": "L03",
        "name": "自愈反思层 (Reflexive Healing & Boundary Critic Layer)",
        "audit": "检查原型缺漏自愈能力与越界红线；自愈缺失的门禁成败线与佐证点，强力拦截越界做生产工程无 handoff 及占位符伪造。",
        "bench": "Reflexion / OpenHands / Critic-Agent (Stars > 40k)",
        "engine_module": "engines.reflexive_healer",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "heal", "--type", "mvp", "--input", "examples/slice.json"],
        "artifact_expected": "engines/reflexive_healer.py",
    },
    {
        "round": 4,
        "layer": "L04",
        "name": "领域账本层 (Tech Spec Ledger & Unified Design Tokens)",
        "audit": "检查前端组件与原型规范基准是否统一；验证 TECH_SPEC.md 动态加载，统一定义色彩Token、响应式断点与A11y阈值，防止多轮口径漂移。",
        "bench": "Style Dictionary / awesome-design-md (Stars > 15k)",
        "engine_module": "engines.tech_spec_ledger",
        "verify_cmd": [sys.executable, "-c", "from engines.tech_spec_ledger import TechSpecLedger; ledger=TechSpecLedger(); s=ledger.load_spec(); assert s['tokens']; print('L04 Spec Ledger OK')"],
        "artifact_expected": "TECH_SPEC.md",
    },
    {
        "round": 5,
        "layer": "L05",
        "name": "质感去劣化 (Prototype SlopGuard & Anti-Placeholder)",
        "audit": "检查 AI 原型假大空占位与伪劣代码；通过 SlopGuard 进行可行动性审计并物理替换，剔除 TODO、占位废话与无意义 Mock。",
        "bench": "reviewdog / StyleGuide / Biome (Stars > 10k)",
        "engine_module": "engines.prototype_slop_guard",
        "verify_cmd": [sys.executable, "-c", "from engines.prototype_slop_guard import PrototypeSlopGuard; g=PrototypeSlopGuard(); res=g.audit_text('此处界面稍后补充'); assert not res['is_clean']; print('L05 SlopGuard OK')"],
        "artifact_expected": "engines/prototype_slop_guard.py",
    },
    {
        "round": 6,
        "layer": "L06",
        "name": "横向决策层 (Comparative Scenario Matrix Layer)",
        "audit": "检查是否支持横向多维原型权衡；拒绝单一设计一锤子买卖，自动裂变【极简MVP版 / 标准组件版 / 生产就绪版】三维交付看板与ROI矩阵。",
        "bench": "Stylescapes / Scenario Planning (Stars > 5k)",
        "engine_module": "engines.scenario_matrix",
        "verify_cmd": [sys.executable, "-c", "from engines.scenario_matrix import ScenarioMatrix; m=ScenarioMatrix(); sc=m.generate_matrix('AI落地页'); assert len(sc['scenarios'])==3; print('L06 Scenario Matrix OK')"],
        "artifact_expected": "engines/scenario_matrix.py",
    },
    {
        "round": 7,
        "layer": "L07",
        "name": "伴生消费层 (Downstream Consumption & Asset Bundle)",
        "audit": "检查输出物是否具备下游机器可消费性；伴随导出 component_ast.json、prototype_bundle.json 与 sarif 审计规范。",
        "bench": "microsoft/sarif-tools / Component-AST (Stars > 10k)",
        "engine_module": "engines.asset_bundle",
        "verify_cmd": [sys.executable, "-c", "import os; from engines.asset_bundle import AssetBundle; b=AssetBundle(); res=b.export_bundle('r08_test_run', {'components':[]}); assert os.path.exists(res['bundle_path']); print('L07 Asset Bundle OK')"],
        "artifact_expected": "engines/asset_bundle.py",
    },
    {
        "round": 8,
        "layer": "L08",
        "name": "局部差量层 (RFC 6902 Component Patch & Incremental Diff)",
        "audit": "检查局部微调效率；改动单处组件或Token无需全量重写原型，基于 RFC 6902 生成差量补丁与组件树增量置换。",
        "bench": "RFC 6902 (JSON Patch) / diff-match-patch (Stars > 8k)",
        "engine_module": "engines.diff_patch_engine",
        "verify_cmd": [sys.executable, "-c", "from engines.diff_patch_engine import DiffPatchEngine; e=DiffPatchEngine(); p=e.create_patch({'btn':'blue'}, {'btn':'green'}); assert len(p)==1; print('L08 DiffPatch OK')"],
        "artifact_expected": "engines/diff_patch_engine.py",
    },
    {
        "round": 9,
        "layer": "L09",
        "name": "会话记忆层 (Persistent Session State & Disambiguation)",
        "audit": "检查多轮会话记忆穿透能力；在 session_state.json 中维护记忆池，提供自然语言代词消歧（'按刚才的第二套方案调整'）与快照回滚。",
        "bench": "MemGPT (Letta) / LangGraph State Store (Stars > 15k)",
        "engine_module": "engines.session_memory",
        "verify_cmd": [sys.executable, "-c", "from engines.session_memory import PrototypeSessionMemory; m=PrototypeSessionMemory(); res=m.resolve_pronouns('按刚才的落地页方案'); assert res['had_ambiguity']; print('L09 SessionMemory OK')"],
        "artifact_expected": "engines/session_memory.py",
    },
    {
        "round": 10,
        "layer": "L10",
        "name": "工业容灾层 (Watchdog Circuit Breaker & Telemetry)",
        "audit": "检查生产环境硬仗容灾；具备看门狗硬熔断、指数退避重试，以及全链路 telemetry.jsonl 追踪可观测性。",
        "bench": "Temporal / OpenTelemetry / Tenacity (Stars > 25k)",
        "engine_module": "engines.telemetry_watchdog",
        "verify_cmd": [sys.executable, "-c", "from engines.telemetry_watchdog import WatchdogBreaker, TelemetryTracer; b=WatchdogBreaker(); t=TelemetryTracer(); t.record_span('r08_test', 4.2, 'OK'); print('L10 Watchdog & Telemetry OK')"],
        "artifact_expected": "engines/telemetry_watchdog.py",
    },
]

_CORE = AutoEvolveCore(
    role="r08-wajiancheng-mvp",
    here=HERE,
    state_file=STATE_FILE,
    stages=EVOLUTION_STAGES,
    empty_state={
        "agent": "r08-wajiancheng-mvp",
        "initialized_at": NOW,
        "current_round": 0,
        "completed_rounds": [],
        "round_history": [],
    },
    save_makedirs=True,
    regression="tests_only",
)

_FLOW = RoundFlow(
    audit_caption="\n[步骤 1: 穿透体检 (Reality Audit)]",
    audit_label="   病灶扫描: ",
    bench_caption="\n[步骤 2: 标杆对齐 (Benchmark Sourcing)]",
    bench_label="   参考项目: ",
    upgrade_caption="\n[步骤 3: 架构跃迁 (Architectural Upgrade)]",
    artifact_placement="step3",
    artifact_missing="   [FAIL] 期望物理模块不存在: {artifact}",
    artifact_ok="   [OK] 物理模块已就绪: {artifact}",
    cli_caption="\n[步骤 4: 物理工件验收 (Physical Artifact Validation)]",
    cli_cmd_label="   执行验证命令: {cmd}",
    cli_fail_mode="both",
    cli_fail="   [FAIL] 物理工件验收失败 (exit={rc})\n   STDOUT: {out}\n   STDERR: {err}",
    cli_ok="   [PASS] 物理工件验证通过: {out}",
    cli_ok_mode="head160",
    regression_caption="\n[步骤 5: 双轨零破坏回归门禁 (Dual Zero-Regression Gate)]",
    regression_fail="   [FAIL] 契约回归失败！破坏了既有基准功能！",
    regression_ok="   [PASS] 契约零破坏回归门禁通过 (原有全部测试 100% ALL GREEN)",
    record_mode="r08",
    state_mode="r08",
    final="\n✅ [ROUND {round:02d} SUCCESS] 第 {round:02d} 轮升级成功打卡！耗时 {elapsed_sec}s",
    final_extra=("   打卡状态已落盘至: {state_file}",),
)


def load_state() -> Dict[str, Any]:
    return _CORE.load_state()


def save_state(state: Dict[str, Any]) -> None:
    _CORE.save_state(state)


def run_cmd(argv: List[str]) -> tuple[int, str, str]:
    return _CORE.run_cmd(argv)


def run_dual_regression() -> bool:
    """运行双轨零破坏回归门禁：全量基准测试 + 演进集成测试。"""
    return _CORE.dual_regression()


def execute_round(round_num: int) -> bool:
    """执行单个具体轮次的演进闭环。"""
    return _CORE.run_round(round_num, _FLOW)


def show_status() -> None:
    state = load_state()
    print("=" * 80)
    print(f"📊 R08 蛙建成 · 十维渐进式演进当前状态 (Universal Metamodel v7.0)")
    print(f"   智能体: {state.get('agent', 'r08-wajiancheng-mvp')}")
    print(f"   当前轮次进度: {state.get('current_round', 0)} / 10")
    print(f"   已完成轮次: {state.get('completed_rounds', [])}")
    print("=" * 80)
    for st in EVOLUTION_STAGES:
        r = st["round"]
        done = r in state.get("completed_rounds", [])
        mark = "✅ [PASS]" if done else "⏳ [PENDING]"
        print(f" {mark} Round {r:02d} | {st['layer']} | {st['name']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="R08 十轮渐进式演进物理执行器")
    parser.add_argument("--status", action="store_true", help="查看演进状态")
    parser.add_argument("--round", type=int, help="执行指定轮次 (1-10)")
    parser.add_argument("--run-all", action="store_true", help="逐轮分步执行全部演进")
    parser.add_argument("--reset", action="store_true", help="重置演进状态机")
    args = parser.parse_args()

    if args.status:
        show_status()
        return 0

    if args.reset:
        if os.path.exists(STATE_FILE):
            os.remove(STATE_FILE)
        print("已重置演进状态机。")
        return 0

    if args.round:
        ok = execute_round(args.round)
        return 0 if ok else 1

    if args.run_all:
        print("开始全量自动化逐轮演进跑批...")
        for r in range(1, 11):
            ok = execute_round(r)
            if not ok:
                print(f"[HALT] 第 {r} 轮演进阻断，熔断终止后续流程！")
                return 1
        print("\n🎉 全部 10 轮演进打卡全满贯！工业级验收通过！")
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
