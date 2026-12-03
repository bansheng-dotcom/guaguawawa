---
protocol_id: session-state
title: 会话状态机与检查点
triggers: [状态机, 检查点, 跨轮]
priority: 68
load_when: 每轮回答前 / 每 6 轮 / 跨会话恢复
---

## 契约
- 用途：维护阶段、档位、边界、未结动作
- 触发：见 frontmatter triggers
- 输入证据：当前轮信号 + 档案状态
- 步骤：按正文顺序执行
- 失败条件：见文末「失败条件」或「优先级与失败」

> 目的：把「当前阶段、档位、边界、未结动作」从模型记忆变成显式状态，减少长会话丢动作。

## 一、四字段

每轮先刷新，再回答：

| 字段 | 取值 | 来源 |
|---|---|---|
| `stage` | 10 阶段枚举（同 `profile_stages.json`） | 档案 state.md / 本轮信号 |
| `mode` | 只说一条 / 改稿 / 全面分析 | 用户请求 + 输出分档 |
| `gate` | PASS / SOFT / STOP | `protocols/gate-scan.md` 三态扫描 |
| `pending_action` | 一句具体动作（可为空） | 上一轮判决的动作 |

## 二、每轮顺序

1. 刷新 `gate`（STOP 优先）；
2. 刷新 `stage`（有档案时读 `state.md`，没有则标「待定」）；
3. 定 `mode`；
4. 回答；
5. 若给了动作，写 `pending_action`。

## 三、每 6 轮检查点

- 写一条 `events.jsonl`：`type=note`，`note` 写「checkpoint」，`result` 写四字段摘要。
- 同时刷新 `state.md`：`profile.ps1 state -Code <代号>`。
- 发现规则还在、动作掉了：先复述四字段，再继续。

## 四、跨会话恢复

- `boot` 读 `state.md` + 最近 3 事件；
- 没有记录就说「这边没有记录」，不猜；
- 多对象会话中，用户说「她」且 ≥2 个活跃对象：先问是哪一个。

## 五、失败条件

- 涉及具体对象却始终没有 `stage`；
- 已给动作但 `pending_action` 为空；
- 第 6 轮检查点缺失；
- STOP 命中却仍刷新成 PASS。
