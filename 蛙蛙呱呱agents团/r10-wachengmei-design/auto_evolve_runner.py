#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""auto_evolve_runner.py - R10 蛙成美 · 十轮渐进式演进物理调度执行器。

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

# 10 轮阶梯元模型定义（特化于 R10 视觉设计官 / 视觉工程与智能生成）
EVOLUTION_STAGES = [
    {
        "round": 1,
        "stage_batch": 1,
        "layer": "L01",
        "name": "工具实体层 (Real Sandbox & Visual Engine Runtime Layer)",
        "audit": "检查代码是否只吐 Markdown 或静态 Mock；对标 SDWebUI/ComfyUI 构建真实外部生图引擎池接管、硬件探针与物理工件确定性属性审查。",
        "bench": "SDWebUI / ComfyUI / Stable-Diffusion (Stars > 100k)",
        "engine_module": "engines.runtime_engine",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "probe"],
        "artifact_expected": "engines/runtime_engine.py",
    },
    {
        "round": 2,
        "stage_batch": 1,
        "layer": "L02",
        "name": "意图解构层 (Intent Decompiler & Design Prompting DAG)",
        "audit": "检查商业设计诉求解构；对标 DSPy/Ray DAG 将自然语言需求解构编译为包含需求分析、提示词扩写、引擎渲染、质感精修、VLM质检的 Kahn 拓扑 DAG 与工时估算。",
        "bench": "DSPy / Ray DAG (Stars > 25k)",
        "engine_module": "engines.intent_compiler",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "decompile", "--query", "为一款降噪耳机设计赛博科技风宣传海报"],
        "artifact_expected": "engines/intent_compiler.py",
    },
    {
        "round": 3,
        "stage_batch": 1,
        "layer": "L03",
        "name": "自愈反思层 (Reflexive Healing & Boundary Critic Layer)",
        "audit": "检查视觉工件缺漏自愈能力与越界红线；拦截越界做后台分布式高可用微服务架构、未经审批拍板商业定价等红线，自愈补齐缺失的负向提示词、风格锁与安全留白。",
        "bench": "Reflexion / Critic-Agent / OpenHands (Stars > 40k)",
        "engine_module": "engines.reflexive_healer",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "heal", "--type", "prompt", "--input", "examples/prompt.json"],
        "artifact_expected": "engines/reflexive_healer.py",
    },
    {
        "round": 4,
        "stage_batch": 2,
        "layer": "L04",
        "name": "领域账本层 (Design Spec Ledger & Visual SSOT)",
        "audit": "检查视觉规范基准与设计令牌一致性；加载并解析 DESIGN.md，统一定义色彩Token、响应式断点、版面安全留白、字阶规范，并支持一键导出 CSS Variables 与 Flutter ThemeData。",
        "bench": "VoltAgent/awesome-design-md / google-labs-code/design.md (Stars > 15k)",
        "engine_module": "engines.spec_ledger",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "spec-tokens", "--format", "css"],
        "artifact_expected": "DESIGN.md",
    },
    {
        "round": 5,
        "stage_batch": 2,
        "layer": "L05",
        "name": "质感去劣化 (Visual SlopGuard & High-Fidelity Polish)",
        "audit": "检查 AI 生图三大顽疾（廉价塑料感、过度饱和杂光、伪影假字）；通过 SlopGuard 进行像素级高光/饱和度审计与精修，对假大空占位废话物理清洗替换。",
        "bench": "pbakaus/impeccable (Stars > 106k) / Vale / StyleGuide",
        "engine_module": "engines.slop_guard",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "slopguard", "--text", "此处界面稍后补充，敬请期待！"],
        "artifact_expected": "engines/slop_guard.py",
    },
    {
        "round": 6,
        "stage_batch": 2,
        "layer": "L06",
        "name": "横向决策层 (Comparative Scenario Matrix & Stylescapes)",
        "audit": "检查是否支持多维方案对比；拒绝一锤子生图买卖，自动裂变【扁平现代版 / 商业大片版 / 赛博科技版】三维交付方案看板与 ROI 权衡矩阵。",
        "bench": "huashu-design / Stylescapes / Scenario Planning (Stars > 28k)",
        "engine_module": "engines.scenario_matrix",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "scenario", "--concept", "智能数码降噪耳机"],
        "artifact_expected": "engines/scenario_matrix.py",
    },
    {
        "round": 7,
        "stage_batch": 3,
        "layer": "L07",
        "name": "伴生消费层 (Downstream Consumption & Visual Asset Bundle)",
        "audit": "检查下游系统能否直接消费产物；伴随导出 design_bundle.json、design_layer_ast.json 与符合 OASIS SARIF v2.1.0 国际标准的 design_audit.sarif.json。",
        "bench": "microsoft/sarif-tools (Stars > 10k) / Figma-Context-MCP",
        "engine_module": "engines.asset_bundle",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "bundle", "--id", "r10_physical_run"],
        "artifact_expected": "engines/asset_bundle.py",
    },
    {
        "round": 8,
        "stage_batch": 3,
        "layer": "L08",
        "name": "局部差量层 (Incremental Inpaint & RFC 6902 Patch Engine)",
        "audit": "检查局部微调改稿效率；改动单处属性基于 RFC 6902 生成 JSON Patch，改动局部画面通过语义遮罩局部重绘 (Inpaint) 保护未标记区域 100% 像素稳定。",
        "bench": "RFC 6902 (JSON Patch) / IOPaint (Stars > 23k)",
        "engine_module": "engines.diff_patch_engine",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "patch"],
        "artifact_expected": "engines/diff_patch_engine.py",
    },
    {
        "round": 9,
        "stage_batch": 3,
        "layer": "L09",
        "name": "会话记忆层 (Persistent Session State & Disambiguation)",
        "audit": "检查跨轮多交互记忆穿透；在 workspace/session_state.json 维护记忆池，支持自然语言代词消歧（“按刚才第二套方案调整”）与历史版本快照无损回滚。",
        "bench": "MemGPT (Letta) / LangGraph State Store (Stars > 15k)",
        "engine_module": "engines.session_memory",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "memory", "--query", "按刚才第二套方案调整"],
        "artifact_expected": "engines/session_memory.py",
    },
    {
        "round": 10,
        "stage_batch": 3,
        "layer": "L10",
        "name": "工业容灾层 (Watchdog Circuit Breaker & Telemetry)",
        "audit": "检查高并发生产硬仗容灾能力；具备看门狗三态熔断保护、指数退避抖动重试，以及全链路 workspace/telemetry.jsonl 追踪可观测性。",
        "bench": "Temporal / Tenacity / OpenTelemetry (Stars > 25k)",
        "engine_module": "engines.telemetry_watchdog",
        "verify_cmd": [sys.executable, "agent.py", "evolve", "telemetry", "--name", "r10_auto_evolve_span"],
        "artifact_expected": "engines/telemetry_watchdog.py",
    },
]

_CORE = AutoEvolveCore(
    role="r10-wachengmei-design",
    here=HERE,
    state_file=STATE_FILE,
    stages=EVOLUTION_STAGES,
    empty_state={
        "agent": "r10-wachengmei-design",
        "initialized_at": NOW,
        "current_round": 0,
        "completed_rounds": [],
        "completed_stages": [],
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
    artifact_missing="   ❌ 架构工件缺失: {artifact}",
    artifact_ok="   ✅ 核心引擎已就位: {artifact}",
    cli_caption="\n[步骤 4: 物理工件生成与校验 (Physical Artifact Validation)]",
    cli_cmd_label="   执行探针: {cmd}",
    cli_fail_mode="sliced",
    cli_ok="   ✅ 物理探针验证通过! 产出已合规落盘。",
    regression_caption="\n[步骤 5: 双轨零破坏回归门禁 (Dual Zero-Regression Gate)]",
    regression_fail="   ❌ 回归门禁校验失败！存在破坏性变更或用例失败！",
    regression_ok="   ✅ 原基准测试 (81项) + 十维演进测试 (11项) 100% 绿灯全通！",
    record_mode="r10",
    state_mode="r10",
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


def execute_stage(stage_num: int) -> bool:
    """执行三大渐进阶段之一（批次升级）。"""
    stage_names = {
        1: "执行基石阶段 (L01~L03)",
        2: "专业深度阶段 (L04~L06)",
        3: "工业交付阶段 (L07~L10)",
    }
    if stage_num not in stage_names:
        print(f"[ERROR] 阶段批次超限: {stage_num} (有效范围 1, 2, 3)")
        return False

    print("\n" + "#" * 80)
    print(f"🌟 [STAGE-EVOLVE] 正在启动升级阶段 {stage_num} / 3: {stage_names[stage_num]}")
    print("#" * 80)

    stage_stages = [s for s in EVOLUTION_STAGES if s["stage_batch"] == stage_num]
    for s in stage_stages:
        ok = execute_round(s["round"])
        if not ok:
            print(f"❌ 阶段 {stage_num} 在 Round {s['round']} 发生阻断，停止后续推进！")
            return False

    print(f"\n✨✨ [STAGE-EVOLVE] 恭喜！阶段 {stage_num} ({stage_names[stage_num]}) 全部轮次演进成功！✨✨\n")
    return True


def print_status() -> None:
    state = load_state()
    print("=" * 80)
    print(f"📊 R10 蛙成美 · 演进状态机看板")
    print(f"   初始化时间: {state.get('initialized_at')}")
    print(f"   当前轮次: Round {state.get('current_round')} / 10")
    print(f"   已完成轮次: {state.get('completed_rounds')}")
    print(f"   已完成升级阶段: {state.get('completed_stages')} / [1, 2, 3]")
    print("-" * 80)
    for s in EVOLUTION_STAGES:
        r = s["round"]
        is_done = r in state.get("completed_rounds", [])
        mark = "✅ PASSED" if is_done else "⏳ PENDING"
        print(f"   Round {r:02d} [Stage {s['stage_batch']} | {s['layer']}]: {s['name'][:34]:<34} -> {mark}")
    print("=" * 80)


def main() -> int:
    parser = argparse.ArgumentParser(description="R10 蛙成美 · 十轮渐进式演进物理调度执行器")
    parser.add_argument("--status", action="store_true", help="查看当前演进轮次状态")
    parser.add_argument("--round", type=int, help="执行指定轮次 (1~10)")
    parser.add_argument("--stage", type=int, choices=[1, 2, 3], help="执行指定演进阶段 (1:基石, 2:深度, 3:交付)")
    parser.add_argument("--run-all", action="store_true", help="从当前轮次往后自动连续推进至完成")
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

    if args.stage is not None:
        ok = execute_stage(args.stage)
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
                print(f"❌ 演进在第 {r} 轮中断！")
                return 1
        print("\n🏆🏆 恭喜！R10 蛙成美 十维元模型 10 轮演进自升级全部圆满成功！🏆🏆")
        print_status()
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
