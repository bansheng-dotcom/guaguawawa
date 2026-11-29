# -*- coding: utf-8 -*-
"""Reusable chat CLI helper for all agents r01-r20.

硬化点（META-001 Stage 3）：
    - 用 `__file__` 推导仓库根并注入 sys.path，不再依赖调用方的 cwd；
    - config 目录默认锚到 agents/configs 的**绝对路径**，异构 cwd 下也能找到；
    - 输出统一走 stdout 的 UTF-8 重配置，Windows 控制台不再乱码。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict, Optional

_HERE = os.path.dirname(os.path.abspath(__file__))
_AGENTS = os.path.dirname(_HERE)
_REPO = os.path.dirname(_AGENTS)
for _p in (_REPO, _AGENTS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from shared.dsh_integration import DSHKnowledgeInjector


def add_chat_parser(subparsers: Any) -> Any:
    """在 argparse 的 subparsers 中注册统一的 chat 子命令。"""
    chat_p = subparsers.add_parser("chat", help="LLM 对话模式：注入知识基座后返回 system prompt")
    chat_p.add_argument("--intent", required=True, help="用户意图描述")
    chat_p.add_argument(
        "--domains",
        default=None,
        help="要注入的知识域（逗号分隔，如 schedule,capacity），默认自动推断",
    )
    chat_p.add_argument(
        "--output", default=None, help="输出 system prompt 到文件（默认打印到 stdout）"
    )
    chat_p.add_argument(
        "--vector", action="store_true", help="使用语义向量检索替代关键词匹配"
    )
    return chat_p


# 角色 → 知识域（P1 方法库）。未登记的角色不注入域知识包。
ROLE_DOMAINS = {
    "r01": ("analysis", "research"),
    "r03": ("review",),
    "r04": ("review",),
    "r05": ("research",),
    "r06": ("analysis",),
    "r11": ("content",),
    "r12": ("content",),
    "r14": ("commerce",),
    "r15": ("supply",),
    "r18": ("supply",),
}


def _load_domain_pack(role_id: str, intent: str, config: Optional[Dict[str, Any]] = None):
    """按角色与意图加载 knowledge/<域>；失败时静默返回 None，不影响原 prompt。

    域清单以 configs/rXX.yaml 的 knowledge_domains 为准（单一事实源），
    未配置时回退到 ROLE_DOMAINS 内置表。
    """
    candidates = tuple((config or {}).get("knowledge_domains")
                       or ROLE_DOMAINS.get(role_id) or ())
    if not candidates:
        return None
    try:
        from shared.knowledge_pack import DOMAIN_ROUTES, load
    except Exception:  # noqa: BLE001
        return None
    budget = int((config or {}).get("knowledge_budget") or 12000)
    if len(candidates) == 1:
        domain = candidates[0]
    else:
        low = str(intent or "").lower()

        def score(d: str) -> int:
            return sum(1 for keys in DOMAIN_ROUTES.get(d, {}).values()
                       for k in keys if k.lower() in low)

        domain = max(candidates, key=score)
    return load(domain, intent, budget_chars=budget)


def handle_chat(args: argparse.Namespace, role_id: str, config_dir: Optional[str] = None) -> int:
    """处理 chat 命令并输出生成的 system prompt。"""
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    if config_dir is None:
        config_dir = os.path.join(_AGENTS, "configs")

    injector = DSHKnowledgeInjector(config_dir=config_dir)
    kb = injector._get_kb(role_id)
    config = injector._load_role_config(role_id)

    domains = (
        args.domains.split(",")
        if getattr(args, "domains", None)
        else kb.get_domain_for_intent(
            args.intent, config.get("keyword_map", {}), use_vector=getattr(args, "vector", False)
        )
    )

    prompt = kb.build_system_prompt(domains=domains, task_context=args.intent)

    # P1：追加领域方法库（按意图选篇、带字符预算）；无对应域时行为与旧版一致
    pack = _load_domain_pack(role_id, args.intent, config)
    if pack and pack.get("text"):
        prompt += (
            "\n\n## 方法库（%s 域）\n\n"
            "> 通用方法论，按意图选取；引用前须与本项目数据核对。\n\n%s"
            % (pack["domain"], pack["text"])
        )
        domains = list(domains) + ["pack:" + pack["domain"]]

    if getattr(args, "output", None):
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(prompt)
        print(json.dumps({"ok": True, "output": args.output, "domains": domains,
                          "prompt_length": len(prompt)}, ensure_ascii=False))
    else:
        print(prompt)

    return 0
