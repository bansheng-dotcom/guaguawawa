---
module_id: target-profile
title: 目标对象档案
triggers: [档案, 建档, 更新档案]
priority: 50
load_when: 用户要建档、读取、更新档案
source_layer: user_report
---

# 目标对象档案（/档案，多对象 v2）

> 用途：用户有**多个具体对象**、要「建档 / 读取 / 更新 / 看趋势 / 归档」时，用脚本真正读写 `%USERPROFILE%\.natural-flow\users\<user_id>\targets\`；未设置用户时兼容旧的 `targets\`。
> 层级是 **用户 → 对象 → 信息**：`<用户名>_<序号>_<自定义标签>`，例如 `Richard_1_海城160`、`Richard_2_皮城黑丝`。`Richard_1` 是稳定 ID，标签可改；`女生特征/聊天记录` 是信息类别，不是固定标签。
> 这不是自动记忆：需要模型在对话开始时读取、在进展变化时更新；没有后台钩子。
> 启用 Git 同步后，私有仓库是权威版本，本地是工作副本；读前 pull、写后 push。网页可直接编辑，离线 pending 与冲突必须明确报告。完整规则见 `protocols/continuity.md` 和 `scripts/git_sync.ps1`。

## 什么时候用

- 用户说「帮我建个档」「记住她的进展」「更新一下她的档案」「读取档案」「看时间线」「归档」；
- 用户给出一个**具体对象**的代号/化名，并提供了画像、阶段、信号、边界、上次互动、下一步中的至少两项；
- 不要为抽象问题、书内案例、没有具体对象的问题建档。

## 目录与命名

```
%USERPROFILE%\.natural-flow\
  current-user.json                  # 当前用户代号，仅本机选择
  users\Richard\
    user.json                        # Richard 的匿名用户元数据
    targets\
      _index.md                      # 显示 Richard_1_海城160 等完整展示键
      Richard_1.md                   # 稳定对象 ID，文件不随标签改变
      Richard_2.md
      _state\Richard_1.md            # 可重建的动态摘要
      _archive\                      # 归档，不删除，序号不复用
    training\                        # Richard 的评估、学习进度、复盘
    self\self.md                     # Richard 自己的卡点
  targets\                           # 旧版无用户目录，继续兼容读取
```

展示键格式：`<用户名>_<序号>_<自定义标签>`；稳定 ID 是 `<用户名>_<序号>`。

| 写法 | 含义 | 更新方式 |
|---|---|---|
| `Richard_1` | 1 号对象的稳定 ID、整份档案与关系字段 | `read` 或 `update -Stage/-Interest/-Next/-Label` |
| `Richard_1_海城160` | 带自定义显示标签的同一对象 | 用于定位/展示；改名仍用稳定 ID + `-Label` |
| `Richard_1 -Info 女生特征` | 她的画像、性格、偏好等特征区 | `update -Info 女生特征 -Value ...`，整区替换 |
| `Richard_1 -Info 聊天记录` | 聊天事实与互动时间线 | `update -Info 聊天记录 -Note ...` 追加 |
| `a_1_女生特征` | 旧版“对象_信息类别”兼容写法 | 等价于 `a_1 -Info 女生特征`，不是新的通用命名规则 |

标签可自由修改，允许 `/` 等展示字符，但不参与文件路径；`\ : * ? " < > |` 不允许。改标签不改变 `Richard_1.md`，也不丢聊天、复盘和 Git 历史。序号由系统分配，归档后也不复用。关系阶段、兴趣、下一步不能通过信息类别键修改。

## 档案结构（frontmatter + 正文）

```yaml
---
code: Richard_1
user_id: Richard
target_seq: 1
display_label: 海城160
aliases: [奶茶店妹]
stage: 邀约见面
stage_since: 2026-11-28
interest: 4
interest_trend: up
source_tier: user_report
boundaries: [不聊前任]
last_contact: 2026-12-02
next_action: 周五下午三点，楼下咖啡
updated: 2026-12-03 21:10
---
## 女生特征
25 岁设计师，偏内向；喜欢手冲和猫。
## 时间线
- 2026-12-02 | 她主动问周末 | 阶段 关系升温→邀约见面 | 兴趣 3→4 | 动作：提议周五咖啡 | 结果：说看看
- 2026-11-28 | 第一次长聊 | 阶段 建立好感→关系升温 | 兴趣 3→3 | 动作：分享歌单 | 结果：她回了两首
```

## 字段

| 字段 | 含义 |
|---|---|
| code | 稳定对象 ID，例如 `Richard_1`；不要用真名、手机号、微信号、邮箱 |
| user_id | 所属用户代号，例如 `Richard`；旧档可缺省 |
| target_seq | 创建时分配的序号，例如 1；归档后不复用 |
| display_label | 用户自定义显示标签，例如 `海城160/36d`；可修改且不影响稳定 ID |
| aliases | 其他别名数组，用于 `resolve` 匹配 |
| stage | 当前阶段，只能取下方 10 个枚举值 |
| stage_since | 进入当前阶段的日期，阶段变化时自动更新 |
| interest | 兴趣 1–5，由用户主观给，不自动推断；旧档迁移为 `unknown` |
| interest_trend | `up / flat / down / unknown`，由脚本按最近 3 条时间线计算 |
| source_tier | `user_report`（用户转述）或 `inference`（推断） |
| boundaries | 她的明确边界数组 |
| last_contact | 最近互动：日期/场景/结果 |
| next_action | 下一步：具体动作 + 时间条件 |
| updated | 脚本自动写入 |

只记必要且脱敏的信息；不存真实姓名、联系方式、私密照片、性细节、违法内容。

## 阶段枚举（写死，不自创）

`初识未联系 / 开场破冰 / 建立好感 / 关系升温 / 邀约见面 / 约会实战 / 亲密升级 / 确立关系 / 长期关系 / 降温结束`

定义见 `references/profile_stages.json`（order / enter_signals / exit_signals）。前 7 个对齐 `j_chat_analysis` 的 7 阶段，后 3 个补长期线。传入枚举外的阶段会 `FAIL invalid stage`。

## 兴趣与趋势

- `interest` 1–5，由用户主观给，不自动推断；
- `interest_trend` 由脚本按最近 3 条时间线计算：`up / flat / down / unknown`；不足 2 条为 `unknown`；
- 禁止把单次回复当趋势；趋势必须来自时间线记录。

## 命令

脚本：`scripts/profile.ps1`。设置当前用户后默认根目录为 `%USERPROFILE%\.natural-flow\users\<user_id>\targets\`；未设置时兼容旧的 `.natural-flow\targets\`。

```powershell
# 初始化（建目录、_template、_index）
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" init

# 选择当前用户（仅本机代号，不是登录；名字只是抽象示例）
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" use-user -UserId "Richard"

# 自动分配 Richard_1、Richard_2；Label 是可修改的显示标签，不做文件名
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" create -UserId "Richard" -Label "海城160/36d" -Portrait "25岁设计师，偏内向" -Stage "开场破冰" -Boundary "不聊前任" -Last "昨天聊了20分钟" -Next "三天内约咖啡" -Interest 3
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" create -UserId "Richard" -Label "皮城黑丝"

# 读取整份档案 / 只读特征 / 只看聊天互动 / 时间线 / 趋势
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" read -Code "Richard_1_海城160/36d"
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" read -Code "Richard_1" -Info "女生特征"
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" read -Code "Richard_1" -Info "聊天记录"
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" timeline -Code "Richard_1"
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" trend -Code "Richard_1"

# 改显示标签：只改 display_label，Richard_1 与历史不变
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" update -Code "Richard_1" -Label "海城160"

# 更新特征（整区替换）；聊天记录只追加
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" update -Code "Richard_1" -Info "女生特征" -Value "25岁设计师，偏内向；喜欢手冲、猫和展览"
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" update -Code "Richard_1" -Info "聊天记录" -Note "她主动分享展览照片，并问我周末做了什么"

# 更新关系字段仍用稳定 ID（阶段变化会自动改 stage_since）
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" update -Code "Richard_1" -Stage "邀约见面" -Interest 4 -Note "她主动问周末" -Result "说看看" -Next "周五下午三点，楼下咖啡"

# 列表（同时同步 _index.md）
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" list

# 解析「她」指的是谁
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" resolve -Mention "小A"

# 归档（移到 _archive，不删除）
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" archive -Code "小A"

# 动态层：把当前档案压成 state.md（阶段/兴趣/趋势/最近3信号/下一步）
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" state -Code "小A"
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" state

# 快照：写 _state\snapshots\YYYY-MM-DD-<代号>.json
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\profile.ps1" snapshot -Code "小A"

# 统一门面（推荐，等价于上面）
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\mikey.ps1" boot -Json
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill>\scripts\mikey.ps1" state -Code "小A"
```

## 动态层 `state.md`

- 位置：`targets\_state\<代号>.md`，由 `create/update/state` 自动刷新，不手工编辑。
- 内容：`stage / interest / trend / last_contact / next_action / updated` + 当前状态一句话 + 最近 3 条时间线 + 下一步。
- `boot` 先读 state（约 200 tokens），再读 profile frontmatter（约 300），再读最近 3 事件（约 150）；不整档重读。
- state 与 profile 冲突时，以 **profile frontmatter** 为准，并立刻重跑 `state` 修正。
- state 缺失时，`boot` 用 profile 现算并补写，不报错。

## `resolve` 的三种结果

- 唯一命中：`OK <代号> <路径>`，并输出档案内容；
- 多命中：`MULTI 小A,小B`，要求用户选一个，不猜；
- 0 命中：`NONE`，提示先 `list` 或先 `create`。

## 多对象硬规则

1. 分析 a_1 时不得引用 a_2 的任何信息；a、b 两个用户的档案也不得混用；
2. 用户提「她」且当前会话有 ≥2 个活跃对象 → 先问一句「你说的是 a_1 还是 a_2」，不猜；
3. `_index.md` 每次 `create/update/list/archive` 后同步，不允许只有分档没有总览；
4. 同一对象只保留一份档案；改名用 `aliases`，不新建重复档；`a_1_女生特征` 等信息键永远指向 `a_1.md`；
5. 用户前缀与当前用户不一致时停止并报告，不自动改判归属。

## v1 旧档迁移

旧 8 字段文件（`# Target Profile` + `- Code: ...`）在 `read/list/update` 时自动迁移：

- 补 `interest: unknown`、`interest_trend: unknown`、`source_tier: user_report`；
- `stage_since` 取旧 `Updated`（没有则取当前时间）；
- 旧 `Portrait` 进「画像」，旧 `Last` 进「时间线」首条；
- 迁移后写回新格式，不破坏已有内容。

## 跨对话怎么用

1. **开始**：用户提到某个具体对象时，先 `resolve -Mention "代号/别名"`；不确定有哪些档案就先 `list`。有档案时用 `boot` 读动态层摘要，不整档重读。
2. **过程中**：阶段、兴趣、边界、上次互动、下一步有变化时，`update` 对应字段，并写一条 `-Note`。
3. **结束**：不需要专门写「结束」命令；最后一次 `update` 就是落盘。
4. **前提**：同一台机器、同一个用户目录、文件没有被删除；跨设备不会自动同步。
5. **没有自动加载**：不要声称「我自动记住了」；要么本次对话里读到过，要么刚跑过 `read`。

## 失败处理

- `FAIL target exists`：档案已存在；确认是否要覆盖，覆盖加 `-Force`，或者改用 `update`。
- `FAIL target not found`：先 `list` 确认代号，或先 `create`。
- `FAIL invalid stage`：只用 10 个枚举阶段，不自创。
- `FAIL privacy: ...`：真名/手机号/微信号/邮箱不允许入库，改用代号。
- 环境不允许写用户目录：明确告诉用户「当前环境不能写 `%USERPROFILE%\.natural-flow\targets\`」，不要假装已保存；可征得同意后用 `-Root` 指到工作区路径。

## 安全

- 仍然先过 `boundary_gate`：明确拒绝、醉酒、胁迫、未成年、骚扰，一律按硬底线处理，不因建档而继续推进。
- 不把档案内容用于威胁、纠缠、报复、曝光；用户要求这些时拒绝。
- 档案不存私密照片、性细节、身份证号、住址门牌。

## 使用者自档（他，不是她）

目标档案记她；自档记**使用者自己**的卡点，两个档案分开。

- **存储**：`%USERPROFILE%\.natural-flow\self\self.md`。
- **脚本**：`scripts/self_profile.ps1 add|list|read`。
- **什么时候记**：用户说「没敢发/没敢约/没转场/临阵撤了/又怂了」，或描述了类似行为；用户说「别记」就不记。
- **每条记**：日期；卡点（开场不敢开/聊热不敢约/约出不敢转场/临门退缩/其他）；当时的原话；后来怎么处理；结果。
- **只记他的行为与原话**，不记她的隐私细节、真名、联系方式。
- **重复模式**：同一卡点 ≥3 条，下一次相关回答先点模式，再给动作。

### 训练复盘（另存，不混进自档）

- **存储**：`%USERPROFILE%\.natural-flow\training\reviews.jsonl`（追加）+ `state.json` / `state.md`（状态）+ `plans\`（计划）。
- **命令**：`scripts/self_profile.ps1 review|review-list|status`，或统一门面 `mikey.ps1 self ...`。
- **记录维度**：时间、路径、周次、阶段、任务、场景、我做了什么、对方反应、结果、自评 1–5、状态 1–5、证据、下次动作。
- **状态跟踪**：连续 3 次同场景 ≤3 分 → 卡点；连续 3 次 ≥4 分 → 可进阶；7 天无复盘 → 停滞。
- **完整规则**：`protocols/training.md`；训练记录与目标档案、自档三者分开，不互相覆盖。
