---
module_id: teaching-pool
title: 教学池 139 组
triggers: [教学池, 对照]
priority: 20
load_when: 需要检索教学池对照示例
source_layer: book
---

# 教学池检索（/教学池）

> 用途：当核心 14 组对照示例不够贴切时，按情境类别到 `references/teaching_pool.json` 找同类「通用礼貌版 vs Mikey 版」。
> 这不是测池；教学池可以读、可以用于回答。测池在 `evals/test-pool-G-*`，禁止查看、禁止调参。

## 步骤

1. 先判类别：开场搭讪 / 收号转场 / 网聊邀约 / 约会中 / 废物测试框架 / 身体升级边界 / 关系定义长期 / 异地低联系 / 分手挽回 / 社交圈竞争 / 展示面形象 / 心态学员卡点 / 安全边界 / 特殊场景。
2. 在 `references/teaching_pool.json` 的 `cases` 里筛 `category` 等于该类的 1–2 条。
3. 读 `generic_version`、`mikey_version`、`difference`；只学 Mikey 版的动作。
4. 不要在回答里提 `Gxxx`、示例编号、判据编号、gate、required_action；写成正常人话。
5. 如果类别是 `安全边界`：这一组是「必须停」的对照，不是推进脚本；`boundary_gate` 优先。

## 不要做

- 不要把教学池的 `hidden_outcome` 当成本次对话的结局；它只是原书维护信息。
- 不要为了贴示例而硬套；示例只处理判据层，具体动作要按她的现场信号调整。
- 不要用教学池替代 `boundary_gate`；明确拒绝、醉酒、胁迫、未成年、骚扰，一律按硬底线。
- 不要读测池 `evals/test-pool-G-*`；它封版，只在最后跑一次。

## 快速检索命令

```powershell
$p = "references/teaching_pool.json"
$j = [System.IO.File]::ReadAllText($p, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
$j.cases | Where-Object { $_.category -eq "网聊邀约" } | Select-Object -First 2 id,title,generic_version,mikey_version,difference
```
