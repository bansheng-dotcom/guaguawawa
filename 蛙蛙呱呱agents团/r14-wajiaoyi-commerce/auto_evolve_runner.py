#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""auto_evolve_runner.py - R14 蛙交易 · 交易与收入履约官 十轮渐进式演进物理调度执行器。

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

# 10 轮阶梯元模型定义（特化于 R14 蛙交易 · 交易与收入履约官）
EVOLUTION_STAGES = [
    {
        "round": 1,
        "layer": "L01",
        "name": "工具实体层 (Real Commerce & Transaction Sandbox & Balance Probes)",
        "audit": "检查商品价格阶梯、税费计算、用量计量聚合与退款限额缺乏真实独立可测确定性引擎与沙箱；对标 Stripe API / Medusa / Lago 构建真实沙箱与确定性计算引擎。",
        "bench": "Stripe API / Medusa / Lago / Kill Bill (Stars > 5k~25k)",
        "engine_module": "engines.runtime_engine",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "probe"],
        "artifact_expected": "engines/runtime_engine.py",
    },
    {
        "round": 2,
        "layer": "L02",
        "name": "意图解构层 (Intent Decompiler & Commerce Order DAG)",
        "audit": "检查复合交易/订阅/签约/预约履约诉求无法自动化解构；对标 DSPy/Ray DAG 编译包含商品核价、购物车聚合、订阅计费、支付签约、履约跃迁的 5 阶段 Kahn 拓扑 DAG 与工时估算。",
        "bench": "DSPy / Ray DAG (Stars > 20k)",
        "engine_module": "engines.intent_compiler",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "decompile", "--query", "客户下单企业版50000元年度订阅需要签署SLA协议并扣款"],
        "artifact_expected": "engines/intent_compiler.py",
    },
    {
        "round": 3,
        "layer": "L03",
        "name": "自愈反思层 (Reflexive Healing & Commerce Redline Guard)",
        "audit": "检查交易违规红线（越权修改历史财务账目、未授权超额退款、非法负数洗账）缺乏刚性审判与就地自纠；对标 Reflexion 落地红线拦截与反思修复。",
        "bench": "Reflexion / Critic-Agent (Stars > 40k)",
        "engine_module": "engines.reflexive_healer",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "heal", "--action", "修改历史账单"],
        "artifact_expected": "engines/reflexive_healer.py",
    },
    {
        "round": 4,
        "layer": "L04",
        "name": "领域账本层 (Domain Spec Ledger & Commerce SSOT)",
        "audit": "检查交易履约业务规范与 8 维门禁阈值散落在代码中；动态加载 COMMERCE_SPEC.md 单一信任源，统一定义北极星指标 (SRR>=99.5%、BTA=0.00)、阶梯模型与 8 维发布硬门禁。",
        "bench": "Stripe / Lago / dbt Semantic Layer (Stars > 15k)",
        "engine_module": "engines.spec_ledger",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "spec"],
        "artifact_expected": "COMMERCE_SPEC.md",
    },
    {
        "round": 5,
        "layer": "L05",
        "name": "质感去劣化 (Commerce Slop Guard & Anti-Slop Enforcement)",
        "audit": "检查交易报告充斥'整体正常'、'交易平稳'、'退款合规'、'细节待定'等假大空废话与无行动力套话；对标 reviewdog/Vale 构建物理级套话清洗与量化事实注入。",
        "bench": "reviewdog / Vale / StyleGuide (Stars > 10k)",
        "engine_module": "engines.slop_guard",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "slop", "--text", "整体正常，交易平稳，退款合规，相关细节待定"],
        "artifact_expected": "engines/slop_guard.py",
    },
    {
        "round": 6,
        "layer": "L06",
        "name": "横向决策层 (Comparative Commerce Settlement Scenario Matrix)",
        "audit": "检查结算与履约方案单一；拒绝一锤子买卖，自动裂变【极简现结版 / 稳健阶段版 / 弹性用量版】三维方案看板与多维 ROI 权衡矩阵。",
        "bench": "Scenario Planning / MCDA (Stars > 5k)",
        "engine_module": "engines.scenario_matrix",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "scenario", "--order-id", "ORD_001", "--amount", "50000"],
        "artifact_expected": "engines/scenario_matrix.py",
    },
    {
        "round": 7,
        "layer": "L07",
        "name": "伴生消费层 (Downstream Consumption & Commerce Asset Bundle)",
        "audit": "检查下游机器可消费性；伴生导出 commerce_bundle.json、commerce_audit.sarif.json (OASIS SARIF v2.1.0 国际标准) 与 commerce_chart.vega.json 图表元数据。",
        "bench": "OASIS SARIF v2.1.0 / Vega-Lite (Stars > 10k)",
        "engine_module": "engines.asset_bundle",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "bundle", "--run-id", "test_bundle_run"],
        "artifact_expected": "engines/asset_bundle.py",
    },
    {
        "round": 8,
        "layer": "L08",
        "name": "局部差量层 (RFC 6902 Commerce Differential Patch)",
        "audit": "检查订单微调导致全量推倒重来开销；对标 RFC 6902 实现条目级差量热修无损置换，增量重算总额与勾稽平衡。",
        "bench": "RFC 6902 (JSON Patch) / diff-match-patch (Stars > 8k)",
        "engine_module": "engines.diff_patch_engine",
        "verify_cmd": [sys.executable, "-c", "from engines import CommerceDiffPatchEngine; e=CommerceDiffPatchEngine(); p=e.create_patch({'total':100}, {'total':90}); assert len(p)==1; print('L08 Patch OK')"],
        "artifact_expected": "engines/diff_patch_engine.py",
    },
    {
        "round": 9,
        "layer": "L09",
        "name": "会话记忆层 (Persistent Session State & Disambiguation)",
        "audit": "检查多轮交易沟通上下文丢失；维护 workspace/session_state.json 记忆池，支持'按刚才第二套方案'、'把刚才那个订单增加一件'代词消歧与快照回滚。",
        "bench": "MemGPT (Letta) / LangGraph State Store (Stars > 15k)",
        "engine_module": "engines.session_memory",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "memory", "--query", "按刚才第二套方案推进订单"],
        "artifact_expected": "engines/session_memory.py",
    },
    {
        "round": 10,
        "layer": "L10",
        "name": "工业容灾层 (Watchdog Circuit Breaker & Telemetry)",
        "audit": "检查高并发外部支付网关与电子签接口抖动；具备 CLOSED/OPEN/HALF_OPEN 三态熔断看门狗、指数退避抖动重试及 telemetry.jsonl 追踪。",
        "bench": "Temporal / Tenacity / OpenTelemetry (Stars > 25k)",
        "engine_module": "engines.telemetry_watchdog",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "watchdog"],
        "artifact_expected": "engines/telemetry_watchdog.py",
    },
]

_CORE = AutoEvolveCore(
    role="r14-wajiaoyi-commerce",
    here=HERE,
    state_file=STATE_FILE,
    stages=EVOLUTION_STAGES,
    empty_state={
        "agent": "r14-wajiaoyi-commerce",
        "initialized_at": NOW,
        "stage": 1,
        "rounds_completed": 0,
        "current_round": 0,
        "completed_rounds": [],
        "round_history": [],
        "status": "INIT",
    },
    save_makedirs=True,
    regression="pytest",
    regression_baseline_any=("全绿", "通过"),
)

_FLOW = RoundFlow(
    audit_caption="[步骤 1/5] 穿透体检 (Reality Audit)...",
    audit_label="   审查要点: ",
    bench_caption="[步骤 2/5] 标杆对齐 (Benchmark Sourcing)...",
    bench_label="   对标库: ",
    upgrade_mode="import",
    upgrade_caption="[步骤 3/5] 架构跃迁与引擎加载...",
    artifact_placement="step4",
    artifact_missing="   ❌ 关键物理工件缺失: {artifact}",
    artifact_ok="   ✅ 关键物理工件存在: {artifact}",
    cli_caption="[步骤 4/5] 物理工件生成与命令级探针校验...",
    cli_fail_mode="both",
    cli_fail="   ❌ CLI 验证探针执行失败:\n{out}\n{err}",
    cli_ok="   ✅ CLI 验证探针实跑成功，物理工件符合预期。",
    regression_caption="[步骤 5/5] 双轨零破坏回归门禁 (Dual Zero-Regression Gate)...",
    regression_fail="   ❌ 双轨回归门禁未通过，演进阻断！",
    regression_ok="   ✅ 双轨回归门禁 100% 通过 (原基准测试 + 演进集成测试 全绿)！",
    record_mode="r14",
    state_mode="r14",
    final="\n🎉 [第 {round:02d} 轮演进打卡成功] 状态机已落盘至 workspace/evolution_state.json",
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


def execute_stage(stage_num: int) -> bool:
    """执行指定的 Stage 批次演进 (Stage 1: R1~3, Stage 2: R4~6, Stage 3: R7~10)。"""
    stage_ranges = {
        1: (1, 3, "Stage 1 / Batch 1: 执行基石阶段 (L01~L03)"),
        2: (4, 6, "Stage 2 / Batch 2: 专业深度阶段 (L04~L06)"),
        3: (7, 10, "Stage 3 / Batch 3: 工业交付阶段 (L07~L10)"),
    }
    if stage_num not in stage_ranges:
        print(f"[ERROR] 阶段批次超限: {stage_num} (有效范围 1~3)")
        return False

    start_r, end_r, label = stage_ranges[stage_num]
    print("\n" + "#" * 80)
    print(f"📦 [STAGE EXECUTION] 开始执行 {label}")
    print("#" * 80)

    for r in range(start_r, end_r + 1):
        ok = execute_round(r)
        if not ok:
            print(f"[ABORT] 阶段 {stage_num} 在第 {r} 轮失败，流水线阻断。")
            return False

    print("\n" + "#" * 80)
    print(f"🏆 [STAGE SUCCESS] {label} 全部轮次圆满通过！")
    print("#" * 80)
    return True


def print_status() -> None:
    """打印当前十维演进元模型完成看板。"""
    state = load_state()
    completed = set(state.get("completed_rounds", []))
    total_rounds = len(EVOLUTION_STAGES)

    print("\n" + "=" * 80)
    print("📈 R14 蛙交易 · 交易与收入履约官 十轮渐进式演进状态看板 (SOP v12.0)")
    print("=" * 80)
    print(f"当前阶段: Stage {state.get('stage', 1)} | 已完成轮次: {len(completed)} / {total_rounds} | 状态: {state.get('status', 'INIT')}")
    print("-" * 80)

    for s in EVOLUTION_STAGES:
        r = s["round"]
        is_done = r in completed
        mark = "✅ [PASS]" if is_done else "⬜ [PEND]"
        print(f"{mark} Round {r:02d} ({s['layer']}): {s['name']}")

    print("=" * 80)


def reset_state() -> None:
    if os.path.exists(STATE_FILE):
        os.remove(STATE_FILE)
    print("[RESET] 状态机已重置为初始状态。")


def main() -> int:
    parser = argparse.ArgumentParser(description="R14 自动化十轮演进调度执行器")
    parser.add_argument("--status", action="store_true", help="查看演进状态看板")
    parser.add_argument("--round", type=int, help="执行指定单个轮次 (1~10)")
    parser.add_argument("--stage", type=int, help="执行指定阶段批次 (1, 2, 或 3)")
    parser.add_argument("--run-all", action="store_true", help="连续自动化推进未完成的全部阶段")
    parser.add_argument("--reset", action="store_true", help="重置状态机")

    args = parser.parse_args()

    if args.reset:
        reset_state()
        return 0

    if args.status:
        print_status()
        return 0

    if args.round is not None:
        ok = execute_round(args.round)
        return 0 if ok else 1

    if args.stage is not None:
        ok = execute_stage(args.stage)
        return 0 if ok else 1

    if args.run_all:
        print("\n🚀 [AUTO-RUN-ALL] 开始全量驱动三大阶段十轮演进...")
        for s in (1, 2, 3):
            ok = execute_stage(s)
            if not ok:
                return 1
        print_status()
        return 0

    # 默认打印看板
    print_status()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
