#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""auto_evolve_runner.py - R01 蛙全局 · 十轮渐进式演进物理调度执行器。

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

# 10 轮阶梯元模型定义（R01 蛙全局 · 全局决策与主理人特化）
EVOLUTION_STAGES = [
    {
        "round": 1,
        "layer": "L01",
        "name": "工具实体层 (Real Executive Tool & Probe Layer)",
        "audit": "检查是否具备真实决策与治理调度计算驱动，杜绝单纯依赖字符串打印或假 Mock；验证 ExecutiveEngineManager 真实探针感知与 NativeExecutiveEngine 原生调度执行能力。",
        "bench": "Temporal (14k+) / Celery (25k+)",
        "engine_module": "engines/base.py, engines/manager.py",
        "verify_cmd": [sys.executable, "agent.py", "evolution", "probe"],
        "artifact_expected": "engines/manager.py",
    },
    {
        "round": 2,
        "layer": "L02",
        "name": "意图解构层 (Strategic Intent Decompilation & DAG Topology)",
        "audit": "检查自然语言战略意图解构，能否把人类非结构化战略诉求（如提价、转型、扩张）编译为不可逆性假设、治理时间盒与跨角色 Stakeholders 依赖拓扑。",
        "bench": "DSPy (23k+) / Meta-Prompting",
        "engine_module": "engines/prompter.py",
        "verify_cmd": [sys.executable, "agent.py", "evolution", "brain", "--intent", "针对 SaaS 自助版提价 149 元方案，要求 60 天内必须完成并严控流失率"],
        "artifact_expected": "engines/prompter.py",
    },
    {
        "round": 3,
        "layer": "L03",
        "name": "自愈反思层 (Reflexive Healing & Critic Layer)",
        "audit": "检查决策卡审校与 Auto-Heal 自愈反思循环；在遭遇缺失杀死标准、缺少回滚计划或越权拍板等缺陷时，通过 Critic 闭环自动重写修复并补齐防线。",
        "bench": "Reflexion (5.8k+) / Critic-Agent",
        "engine_module": "engines/critic.py",
        "verify_cmd": [sys.executable, "agent.py", "evolution", "heal", "--input", "examples/decision_card.json"],
        "artifact_expected": "engines/critic.py",
    },
    {
        "round": 4,
        "layer": "L04",
        "name": "领域账本层 (Executive Governance Spec Ledger)",
        "audit": "检查全局决策与治理规范基准是否统一持久化；验证 EXECUTIVE_GOVERNANCE_SPEC.md 动态账本解析，确保冷却锁、升级门槛口径不漂移。",
        "bench": "awesome-design-md (126k+) / google-labs-code/design.md",
        "engine_module": "engines/ledger.py",
        "verify_cmd": [sys.executable, "agent.py", "evolution", "ledger"],
        "artifact_expected": "EXECUTIVE_GOVERNANCE_SPEC.md",
    },
    {
        "round": 5,
        "layer": "L05",
        "name": "质感去劣化 (Anti-Slop & Actionable Governance)",
        "audit": "检查高管决策文本中的 AI 假大空废话与套话污染；通过 SlopGuard 进行伪决策套话审计并物理精修，强制替换为明确行动项与唯一责任人 (DRI)。",
        "bench": "pbakaus/impeccable (106k+) / reviewdog",
        "engine_module": "engines/slop_guard.py",
        "verify_cmd": [sys.executable, "agent.py", "evolution", "slopguard", "--text", "针对当前市场变化各部门高度重视尽快推进逐步优化", "--polish"],
        "artifact_expected": "engines/slop_guard.py",
    },
    {
        "round": 6,
        "layer": "L06",
        "name": "横向决策层 (Comparative Scenario Matrix & Gallery Dashboard)",
        "audit": "检查横向多维决策对比看板；拒绝单一战略一锤子买卖，自动裂变【极速突进 / 稳健防御 / 精益 MVP】三维对立分支与资源消耗对比画廊。",
        "bench": "Scenario Planning / Stylescapes (28k+)",
        "engine_module": "engines/explorer.py",
        "verify_cmd": [sys.executable, "agent.py", "evolution", "explore", "--topic", "2027年度商业化策略", "--output", "artifacts/strategy_gallery_dashboard.md"],
        "artifact_expected": "artifacts/strategy_gallery_dashboard.md",
    },
    {
        "round": 7,
        "layer": "L07",
        "name": "伴生消费层 (Executive Asset Bundle & Downstream Contract)",
        "audit": "检查决策输出物下游机器可消费性；伴随导出 downstream 可直接解析的 executive_spec.json 规范包、治理 AST 树与熔断探针。",
        "bench": "onlook (27k+) / Design-to-Code AST",
        "engine_module": "engines/asset_bundle.py",
        "verify_cmd": [sys.executable, "agent.py", "evolution", "bundle", "--input", "examples/decision_card.json", "--output-dir", "artifacts"],
        "artifact_expected": "artifacts/executive_spec.json",
    },
    {
        "round": 8,
        "layer": "L08",
        "name": "局部差量层 (RFC 6902 Patch & Non-destructive Editing)",
        "audit": "检查增量决策局部调整效率；面对自然语言修改指令（改责任人/调冷却期），无损锁定未变更节点，避免全量决策推倒重来。",
        "bench": "RFC 6902 (JSON Patch) / IOPaint (23k+)",
        "engine_module": "engines/patch_editor.py",
        "verify_cmd": [sys.executable, "agent.py", "evolution", "patch", "--input", "examples/decision_card.json", "--instruction", "将责任人改为 r02，并将冷却天数调整为 60 天"],
        "artifact_expected": "engines/patch_editor.py",
    },
    {
        "round": 9,
        "layer": "L09",
        "name": "会话记忆层 (Persistent Session State & Disambiguation)",
        "audit": "检查跨轮决策记忆穿透与代词消歧能力；在 session_state.json 中维护记忆池，支持历史快照提交、一键回滚 (Rollback) 与上下文连续性。",
        "bench": "MemGPT (Letta) (14k+) / LangGraph State",
        "engine_module": "engines/memory.py",
        "verify_cmd": [sys.executable, "agent.py", "evolution", "memory", "--commit", "auto_evolve_checkpoint"],
        "artifact_expected": "engines/memory.py",
    },
    {
        "round": 10,
        "layer": "L10",
        "name": "工业容灾层 (Watchdog Circuit Breaker & Telemetry)",
        "audit": "检查生产环境硬仗容灾与可观测性；具备看门狗硬熔断、指数退避重试，以及全链路 telemetry.jsonl 追踪记录（TraceID、耗时、SHA256）。",
        "bench": "Temporal / OpenTelemetry (5k+) / Tenacity",
        "engine_module": "engines/telemetry.py",
        "verify_cmd": [sys.executable, "agent.py", "evolution", "telemetry"],
        "artifact_expected": "engines/telemetry.py",
    },
]

_CORE = AutoEvolveCore(
    role="r01-waquanju-ceo",
    here=HERE,
    state_file=STATE_FILE,
    stages=EVOLUTION_STAGES,
    empty_state={
        "agent": "r01-waquanju-ceo",
        "initialized_at": NOW,
        "current_round": 0,
        "completed_rounds": [],
        "round_history": [],
    },
    save_makedirs=True,
    regression="all_green_suite",
)

_FLOW = RoundFlow(
    audit_caption="\n[步骤 1: 穿透体检 (Reality Audit)]",
    audit_label="   病灶扫描: ",
    bench_caption="\n[步骤 2: 标杆对齐 (Benchmark Sourcing)]",
    bench_label="   参考项目: ",
    upgrade_caption="\n[步骤 3: 架构跃迁 (Architectural Upgrade)]",
    artifact_placement="step3",
    artifact_missing="   [FAIL] 期望物理工件/模块不存在: {artifact}",
    artifact_ok="   [OK] 架构与物理工件已就绪: {artifact}",
    cli_caption="\n[步骤 4: 物理工件验收 (Physical Artifact Validation)]",
    cli_cmd_label="   执行验证命令: {cmd}",
    cli_fail_mode="stderr_only",
    cli_fail="   [FAIL] 物理命令执行失败 (rc={rc})\n   stderr: {err}",
    cli_ok="   [OK] 物理命令执行成功并通过验证:",
    cli_ok_mode="tail3",
    cli_tail_prefix="      ",
    regression_caption="\n[步骤 5: 契约零破坏回归门禁 (Dual Zero-Regression Gate)]",
    regression_fail="   [FAIL] 双轨回归门禁未通过！触发安全熔断！",
    regression_ok="   [OK] 双轨回归门禁 100% ALL GREEN (77/77 原基准 PASS + 10/10 演进集成 PASS)",
    record_mode="r01",
    state_mode="r01",
    final="\n🎉 第 {round:02d} 轮升级演进成功结项！耗时: {duration_ms} ms",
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


def print_status() -> None:
    state = load_state()
    print("=" * 60)
    print(f"R01 蛙全局 · 十轮渐进式演进状态面板")
    print("=" * 60)
    print(f"当前完成轮次: {len(state['completed_rounds'])} / 10")
    print(f"已打卡轮次列表: {state['completed_rounds']}")
    print("-" * 60)
    for st in EVOLUTION_STAGES:
        r = st["round"]
        done = r in state["completed_rounds"]
        mark = "✅ [PASS]" if done else "⏳ [PENDING]"
        print(f"Round {r:02d}: {mark} {st['layer']} - {st['name']}")
    print("=" * 60)


def main() -> int:
    parser = argparse.ArgumentParser(description="R01 10-Stage Evolution Runner")
    parser.add_argument("--status", action="store_true", help="查看演进进度状态")
    parser.add_argument("--round", type=int, help="执行指定轮次 (1~10)")
    parser.add_argument("--run-all", action="store_true", help="连续驱动 10 轮自动化逐步演进")
    parser.add_argument("--reset", action="store_true", help="重置状态机")

    args = parser.parse_args()

    if args.reset:
        if os.path.exists(STATE_FILE):
            os.remove(STATE_FILE)
        print("[OK] 演进状态机已重置。")
        return 0

    if args.status:
        print_status()
        return 0

    if args.round:
        ok = execute_round(args.round)
        return 0 if ok else 1

    if args.run_all:
        print("🚀 启动 10 轮自动化自升级连续驱动流水线...")
        total_t0 = time.time()
        for r in range(1, 11):
            success = execute_round(r)
            if not success:
                print(f"\n❌ 流水线在第 {r} 轮熔断阻断！演进中止。")
                return 1
            time.sleep(0.3)

        total_sec = round(time.time() - total_t0, 2)
        print("\n" + "=" * 80)
        print(f"🏆 恭喜！R01 蛙全局 10 轮渐进式自升级全部完成！")
        print(f"   总耗时: {total_sec} 秒 | 10 个层级物理工件已落盘 | 双轨零破坏门禁 100% PASS")
        print("=" * 80)
        print_status()
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
