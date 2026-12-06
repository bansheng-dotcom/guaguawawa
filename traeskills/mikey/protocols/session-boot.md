---
protocol_id: session-boot
title: 会话开机协议
triggers: [开机, 接着上次, 上次说到哪, 之前那个对象]
priority: 70
load_when: 会话开始 / 用户提到已有对象 / 接着上次聊
---

## 契约
- 用途：会话开机注入动态层摘要
- 触发：见 frontmatter triggers
- 输入证据：对象代号 / 上次会话
- 步骤：按正文顺序执行
- 失败条件：见文末「失败条件」或「优先级与失败」

> 目的：把静态档案变成可调用的上下文。不是后台自动记忆，是**每次开机主动读一次**。

## 一、第 0 步（会话开始，先于一切路由）

1. 用户提到「之前那个 / 上次说的对象 / 我们聊过」，或明显在续上一段关系：先跑

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\profile.ps1 boot
   ```

2. 同时跑训练状态与学习进度（也可直接用 `mikey.ps1 context` 一次读取）：

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\self_profile.ps1 status
   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\learning.ps1 status
   ```

   - 个性化复盘/指定对象时，必须再读 `protocols/continuity.md`；对象用 `resolve/read/timeline`，不能只看各对象总览就给具体建议。

   - 返回 `training=0`：不写训练进度，不假装有记录。
   - 有记录：在摘要末尾加一行「训练：级别/主根因/上次纠正/下一步」，≤60 字；`level` 为空显示“未评估”，不编造等级。
   - 只有 assessment.json 而 state.json 尚未生成时，可读取 assessment；没有评估就直接进入三项诊断，不称 L0。

   - 技能：取已评估维度里最低的一项作为本周重点；`skill_review_due` 非空时提醒“今天该复习 X”。
   - 承诺：`commitments overdue > 0` 时，第一句先问上次承诺是否兑现；没有记录就不说“你有进步”。
   - 到期复习：章节复习仍用 `learn status` 的 `review_due_today / overdue`（工具，不是另一条线）；非零时先提醒复习，再排新内容。

3. 读到的摘要压成 **≤150 字**：各对象代号 + 阶段 + 信号趋势 + 上次判决 + 未结动作；再加上自档最近 3 条卡点与训练状态一行。
4. 没有档案、脚本失败、目录不可写：直接说「没读到档案 / 训练这边没有记录」，不编、不假装记得，然后正常回答。

## 二、每次给完方案（收尾，记一条）

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\profile.ps1 log -Type verdict_given -Code 代号 -Note 加注 -Result 等她回
```

- `-Type` 四选一：`verdict_given`（给了判决）、`action_set`（定了动作）、`outcome`（有了结果）、`note`（普通备注）。
- `-Note` 写判决或动作，`-Result` 写等待中的观察点或已发生的结果。
- 只记必要且脱敏的信息：不写电话、微信、邮箱、真名、隐私原文。
- 用户说「别记」就不记。
- 如果这一轮是训练任务（用户报告练习结果），再写一条训练复盘；没有记录就不要说“你有进步”。

  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\self_profile.ps1 review -Scene 搭讪 -Did "开口说了你好" -Outcome "说完没停" -Score 4 -Next "明天再试3次"
  ```

## 三、需要检索时（替代人工翻目录）

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\profile.ps1 recall -Query 已读不回
```

- 在 48 张卡、70 章、19 个模块、协议里按关键词打分，返回前 3 条路径。
- 拿到路径再 Read，不整库加载。

## 四、事件流

- 存储：`%USERPROFILE%\.natural-flow\events.jsonl`（与 `targets` 同级）。
- 每行一条 JSON：`ts / type / code / note / result`。
- `boot` 只读最近 3 条；不做全量重放，不无限累积。

## 五、边界

- 开机摘要只做上下文，不替代安全前置检查；STOP 仍然先判。
- 未启用 Git 同步时，档案只在本机，换设备就说「这边没有记录」。启用私有仓库同步后，先 `sync pull` 再读；失败时说明使用的是陈旧本地副本，并显示最后同步时间。新设备用 `sync restore` 恢复，不能把未推送的本地 commit 称为云端最新。
- 任何写入失败都如实说失败，不说「已经记住」。

## 六、分层读取（先 state，后 profile）

1. `_state/<代号>.md`（动态层，约 200 tokens）：阶段 / 兴趣 / 趋势 / 上次互动 / 下一步 / 最近 3 信号。
2. `<代号>.md` 只取 frontmatter 摘要（约 300 tokens），不读全文时间线。
3. `events.jsonl` 最近 3 条（约 150 tokens）。
4. `strategy` 仅用户要方案时读（约 400 tokens）。

`boot` 输出 ≤150 字；超了先删画像细节，不删「阶段 / 趋势 / 下一步」。`state` 缺失时用 profile 现算并补写。

## 七、降级矩阵

| 故障 | 表现 | 降级动作 | 禁止 |
|---|---|---|---|
| 档案目录不可写 | `profile.ps1` 返回 FAIL | 只在当前对话用，并说明「没有持久化」 | 说「已保存」 |
| 检索失败/超时 | `recall` 报错或空 | 走 `references/book/TOPICS.json` 静态路径 | 编造卡片 |
| 档案缺失 | `boot` 返回 `targets=0` | 正常回答，不假装记得 | 猜对象信息 |
| 知识库未加载 | 文件读不到 | 只给原则，标「未加载对应章节」 | 引用不存在的出处 |
| 事件写入失败 | 追加报错 | 继续回答，提示「本次未记事件」 | 静默失败 |

## 八、偏好记忆

- 用户说「换狠一点 / 暖一点 / 别哄我 / 说人话」：写一条 `self_profile.ps1 add -Stuck 其他 -Quote "<原话>" -Handled "偏好" -Result "<档位>"`。
- `boot` 读最近 3 条自档，其中标「偏好」的直接套用到本轮语气。
- 偏好只影响语气与长度，不改变安全结论与判决档位。

