#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""auto_evolve_runner.py - R11 蛙点题 · 内容主笔与文案运营 十轮渐进式演进物理调度执行器。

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

# 10 轮阶梯元模型定义（特化于 R11 蛙点题 · 内容主笔与文案运营）
EVOLUTION_STAGES = [
    {
        "round": 1,
        "layer": "L01",
        "name": "工具实体层 (Real Copywriting Sandbox & Lint/Count Engine)",
        "audit": "检查文案排版、敏感词与长度统计是否依赖硬编码或简陋正则；对标 textlint/vale 构建真实 AST 解析与确定性排版 Lint 引擎。",
        "bench": "textlint / reviewdog / vale (Stars > 5k)",
        "engine_module": "engines.copy_runtime_engine",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "probe"],
        "artifact_expected": "engines/copy_runtime_engine.py",
    },
    {
        "round": 2,
        "layer": "L02",
        "name": "意图解构层 (Intent Decompiler & Agile Delivery DAG)",
        "audit": "检查复合运营意图无法结构化拆解；对标 DSPy/Ray DAG 编译为包含选题、受众、钩子、长文、适配的 Kahn 拓扑 DAG 与工时估算。",
        "bench": "DSPy / Ray DAG (Stars > 20k)",
        "engine_module": "engines.intent_compiler",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "decompile", "--query", "写一篇关于企业AI工具落地的长文，提炼小红书和公众号的核心卖点与金句"],
        "artifact_expected": "engines/intent_compiler.py",
    },
    {
        "round": 3,
        "layer": "L03",
        "name": "自愈反思层 (Reflexive Healing & Critic Guard)",
        "audit": "检查广告法违规极限词与未授权发布拦截；拦截'国家级/最佳/100%收益'与空泛'待定'占位，闭环反思自愈补齐核心结构与 CTA。",
        "bench": "Reflexion / Critic-Agent / OpenHands (Stars > 40k)",
        "engine_module": "engines.copy_reflexive_healer",
        "verify_cmd": [sys.executable, "-c", "from engines import CopyReflexiveHealer; h=CopyReflexiveHealer(); r=h.audit_redlines({'text':'国家级最佳品牌，这篇文章可以发布了'}); assert len(r)>=2; print('L03 Critic OK')"],
        "artifact_expected": "engines/copy_reflexive_healer.py",
    },
    {
        "round": 4,
        "layer": "L04",
        "name": "领域账本层 (Domain Spec Ledger & COPY SSOT)",
        "audit": "检查文案规范与字数门禁散落硬编码；动态加载 COPY_SPEC.md，统一定义 8 维发布门禁、平台字数上下限与金句三段式。",
        "bench": "Productboard / StyleGuide / dbt MetricFlow (Stars > 15k)",
        "engine_module": "engines.copy_spec_ledger",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "spec"],
        "artifact_expected": "COPY_SPEC.md",
    },
    {
        "round": 5,
        "layer": "L05",
        "name": "质感去劣化 (Copy Slop Guard & Anti-AI-Fluff)",
        "audit": "检查文案充斥'总而言之'、'毋庸置疑'、'随着科技飞速发展'等 AI 塑料感套话；构建 CopySlopGuard 物理清洗并计算 Actionability 行动力分值。",
        "bench": "reviewdog / Vale / StyleGuide (Stars > 10k)",
        "engine_module": "engines.copy_slop_guard",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "slop", "--text", "总而言之，毋庸置疑，随着科技的飞速发展，转化率大幅提升！"],
        "artifact_expected": "engines/copy_slop_guard.py",
    },
    {
        "round": 6,
        "layer": "L06",
        "name": "横向决策层 (Comparative Scenario Matrix Layer)",
        "audit": "检查文案输出单一无法提供决策选择；拒绝一锤子买卖，自动裂变【极简数据流 / 故事共鸣流 / 爆款转化流】三维文案方案与 ROI 权衡矩阵。",
        "bench": "Stylescapes / Scenario Planning / MCDA (Stars > 5k)",
        "engine_module": "engines.scenario_matrix",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "scenario", "--topic", "AI写作与内容复利"],
        "artifact_expected": "engines/scenario_matrix.py",
    },
    {
        "round": 7,
        "layer": "L07",
        "name": "伴生消费层 (Downstream Consumption & Content Asset Bundle)",
        "audit": "检查下游机器可消费性；伴生导出 content_bundle.json、copy_audit.sarif.json 与 platform_meta.json 资产包。",
        "bench": "OASIS SARIF v2.1.0 / Content-AST (Stars > 10k)",
        "engine_module": "engines.asset_bundle",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "bundle", "--run-id", "test_bundle_run"],
        "artifact_expected": "engines/asset_bundle.py",
    },
    {
        "round": 8,
        "layer": "L08",
        "name": "局部差量层 (RFC 6902 Content Differential Patch)",
        "audit": "检查微调段落需全量重写开销；对标 RFC 6902 实现段落级与字段级 JSON Patch 增量热修，避免冲掉满意部分。",
        "bench": "RFC 6902 (JSON Patch) / diff-match-patch (Stars > 8k)",
        "engine_module": "engines.diff_patch_engine",
        "verify_cmd": [sys.executable, "-c", "from engines import ContentDiffPatchEngine; e=ContentDiffPatchEngine(); p=e.create_patch({'title':'旧标题'}, {'title':'新标题'}); assert len(p)==1; print('L08 Patch OK')"],
        "artifact_expected": "engines/diff_patch_engine.py",
    },
    {
        "round": 9,
        "layer": "L09",
        "name": "会话记忆层 (Persistent Session State & Disambiguation)",
        "audit": "检查多轮创作上下文遗忘；维护 workspace/session_state.json 记忆池，支持'按刚才第二套风格修改'代词消歧与版本快照回滚。",
        "bench": "MemGPT (Letta) / LangGraph State Store (Stars > 15k)",
        "engine_module": "engines.session_memory",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "memory", "--query", "按刚才第二套故事风格改写"],
        "artifact_expected": "engines/session_memory.py",
    },
    {
        "round": 10,
        "layer": "L10",
        "name": "工业容灾层 (Watchdog Circuit Breaker & Telemetry)",
        "audit": "检查长文本生成与外部接口抖动；具备 CLOSED/OPEN/HALF_OPEN 三态熔断看门狗、指数退避抖动重试及 telemetry.jsonl 追踪。",
        "bench": "Temporal / OpenTelemetry / Tenacity (Stars > 25k)",
        "engine_module": "engines.telemetry_watchdog",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "watchdog"],
        "artifact_expected": "engines/telemetry_watchdog.py",
    },
]

_CORE = AutoEvolveCore(
    role="r11-wadianti-copy",
    here=HERE,
    state_file=STATE_FILE,
    stages=EVOLUTION_STAGES,
    empty_state={
        "agent": "r11-wadianti-copy",
        "initialized_at": NOW,
        "current_round": 0,
        "completed_rounds": [],
        "round_history": [],
    },
    save_makedirs=True,
    regression="pytest",
    regression_baseline_any=("全绿",),
)

_FLOW = RoundFlow(
    audit_caption="[步骤 1/5] 穿透体检 (Reality Audit)...",
    audit_label="   审查要点: ",
    bench_caption="[步骤 2/5] 标杆对齐 (Benchmark Sourcing)...",
    bench_label="   对标库: ",
    upgrade_mode="import",
    upgrade_caption="[步骤 3/5] 架构跃迁与引擎加载...",
    artifact_placement="step4",
    cli_caption="[步骤 4/5] 物理工件生成与命令级探针校验...",
    cli_fail_mode="either",
    cli_fail="   ❌ 探针命令校验失败 (exit={rc}):\n{either}",
    cli_ok="   ✅ 探针命令校验通过: {out}...",
    cli_ok_mode="head100",
    regression_caption="[步骤 5/5] 双轨零破坏回归门禁 (Dual Zero-Regression Gate)...",
    regression_fail="   ❌ 回归门禁校验失败！存在破坏性变更或用例失败！",
    regression_ok="   ✅ 回归门禁 100% 绿灯通过！",
    record_mode="r11",
    state_mode="r11",
    final="\n🎉 [AUTO-EVOLVE] 第 {round:02d} 轮演进打卡成功！已持久化至 {state_file}\n",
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


def execute_batch(batch_num: int) -> bool:
    """执行推荐的 3 阶段工作流升级批次：
    Batch 1: Round 1~3 (L01~L03 基石阶段)
    Batch 2: Round 4~6 (L04~L06 深度阶段)
    Batch 3: Round 7~10 (L07~L10 交付阶段)
    """
    batch_map = {
        1: (1, 3, "第 1 轮：执行基石阶段 (L01~L03)"),
        2: (4, 6, "第 2 轮：专业深度阶段 (L04~L06)"),
        3: (7, 10, "第 3 轮：工业交付阶段 (L07~L10)"),
    }
    if batch_num not in batch_map:
        print(f"[ERROR] 无效批次: {batch_num} (有效批次 1~3)")
        return False

    start_r, end_r, batch_name = batch_map[batch_num]
    print("\n" + "#" * 80)
    print(f"🔥 [WORKFLOW BATCH {batch_num}] 启动 {batch_name}")
    print("#" * 80)

    for r in range(start_r, end_r + 1):
        ok = execute_round(r)
        if not ok:
            print(f"💥 批次 {batch_num} 在 Round {r} 失败熔断！")
            return False
        time.sleep(0.3)

    print(f"\n🌟 [WORKFLOW BATCH {batch_num} COMPLETED] {batch_name} 全部阶段顺利达成 100% PASS！\n")
    return True


def print_status() -> None:
    state = load_state()
    print("=" * 80)
    print(f"📊 R11 蛙点题 · 演进状态机看板")
    print(f"   初始化时间: {state.get('initialized_at')}")
    print(f"   当前轮次: Round {state.get('current_round')} / 10")
    print(f"   已完成轮次: {state.get('completed_rounds')}")
    print("-" * 80)
    for s in EVOLUTION_STAGES:
        r = s["round"]
        is_done = r in state.get("completed_rounds", [])
        mark = "✅ PASSED" if is_done else "⏳ PENDING"
        print(f"   Round {r:02d} [{s['layer']}]: {s['name'][:38]:<38} -> {mark}")
    print("=" * 80)


def main() -> int:
    parser = argparse.ArgumentParser(description="R11 蛙点题 · 十轮渐进式演进物理调度执行器")
    parser.add_argument("--status", action="store_true", help="查看当前演进轮次状态")
    parser.add_argument("--round", type=int, help="执行指定轮次 (1~10)")
    parser.add_argument("--batch", type=int, choices=[1, 2, 3], help="执行指定推荐批次 (1:L01~L03, 2:L04~L06, 3:L07~L10)")
    parser.add_argument("--run-all", action="store_true", help="从当前轮次往后自动连续推进")
    parser.add_argument("--reset", action="store_true", help="重置状态机")
    args = parser.parse_args()

    if args.reset:
        if os.path.exists(STATE_FILE):
            os.remove(STATE_FILE)
        print("✅ 演进状态机已重置。")
        return 0

    if args.status:
        print_status()
        return 0

    if args.batch is not None:
        ok = execute_batch(args.batch)
        return 0 if ok else 1

    if args.round is not None:
        ok = execute_round(args.round)
        return 0 if ok else 1

    if args.run_all:
        state = load_state()
        curr = state.get("current_round", 0)
        start = curr + 1
        if start > 10:
            print("✨ 10 轮演进已全部完成！")
            print_status()
            return 0
        for r in range(start, 11):
            ok = execute_round(r)
            if not ok:
                print(f"💥 自动化演进在第 {r} 轮熔断阻断！请排查原因。")
                return 1
            time.sleep(0.3)
        print("🎉 全部 10 轮演进执行完毕！")
        print_status()
        return 0

    print_status()
    return 0


if __name__ == "__main__":
    sys.exit(main())
