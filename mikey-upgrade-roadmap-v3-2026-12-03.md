# mikey 技能升级路线图 v3（2026-12-03）

> 基线：`mikey` v2.53.0（已完成 v2 计划 C01–C16 与 2.51–2.53 的判决层 / 开机协议 / 边界三态 / recall 两轮修复）
> 对照：`D:\蛙蛙呱呱\rsd` 下 11 个仓库
> 边界：只借结构、字段、目录形态、评测方法；不复制任何原文、话术、原子库、公众号引流
> 本文只出方案，不改技能文件、不跑测

---

## 0. 一页结论

1. **15 个维度里，6 个已经够用**：安全合规、少样本对照、输出三档、领域专业度、意图路由、错误反问。这些不再大改，只做回归。
2. **9 个仍有结构缺口**，按收益排序：
   - 上下文利用：没有 `state.md` 动态层，每次开机重复读稳定档案；
   - 工具协同：4 个脚本没有统一门面，模型要靠记忆拼命令；
   - 输出标准化：三档契约靠字符串检查，没有机器可判的 schema；
   - 性能：`recall` 每次全量扫 200+ 文件；
   - 多轮：没有会话状态机，跨轮只靠「每 6 轮重锚」；
   - 指标准确度：部分规则仍是自然语言，未决策表化；
   - 容错：脚本/检索失败没有统一降级矩阵；
   - 自适应：不区分新手/老手、脆弱/稳定；
   - 可观测性：没有结构化运行日志，出问题只能靠翻对话。
3. **最值得先做的 5 件**：
   - `state.md` 动态层 + 分层读取预算（U05/U06）
   - 统一 CLI `mikey.ps1`（U31）
   - 输出 schema 机检（U13）
   - 轻量倒排索引（U23）
   - 同意五要素检查表（U21）
4. **明确不做 4 件**：SQLite FTS5 + 向量索引、全量英译 70 章、自动发消息/读聊天软件、多角色人格并存。

---

## 1. 现状与对照口径

### 1.1 mikey 当前规模（实测）

| 项 | 数值 |
|---|---|
| `SKILL.md` | 394 行 |
| `protocols/` | 15 个 |
| `modules/` | 19 个（最大 `p_techniques` 128.2KB、`o_mikey_theory` 122.5KB、`n_mikey_persona` 69.8KB） |
| 决策卡 | 48 张 + INDEX |
| 书内章节 | 70 章 + 69 节 = 139 文件 |
| 全技能体积 | 10271.4 KB |
| 评测 | `validate.ps1` 22 组、`tests/` 5 套 36 断言、`eval_check.ps1`、`run_artifacts.json` |

### 1.2 已执行基线（不重复立项）

- v2 C01–C16：立场中立 + 安全筛选、改稿意图、带教第 2 步、宽域知识 5 份、多对象档案、模块 frontmatter + catalog、schema + sources + claims、protocols 拆分、三档契约测试、内容隔离、eval_check、人格保真、100 轮、H 池、三态证据、分诊树。
- 2.51.0：判决层、开机协议、边界三态。
- 2.52.0 / 2.53.0：recall 路由层优先、强匹配修复。

### 1.3 rsd 可借清单（按维度）

| 维度 | 主要参照 |
|---|---|
| Prompt 结构 | `simp-skill/prompts/*`（一任务一文件）、`TDSKILL/README.md`（主入口只分诊）、`love-advise-skill/SKILL.md`（四段输出） |
| 上下文/记忆 | `simp-skill/docs/MEM-SYS.md`（profile/state/events/snapshots 四层 + 读取优先级 + token 预算） |
| 多轮 | `HowToGetAlongWithGirls/.../SKILL.md`（阶段标签、语气模式）、`TESTPLAN.md`（12 用例 + 必过项） |
| 证据/容错 | `goutoujunshi/SKILL.md`（事实/推测/未知）、`documentation/architecture.md`（六层信任边界） |
| 安全 | `goutoujunshi/references/knowledge/08`（同意五要素）、`17`（法律转介） |
| 性能 | `game-skill/src/game_kb/core.py`（路由优先 + FTS/向量兜底）、`tests/retrieval_cases.json` |
| 人格保真 | `tong-jincheng-skill/FIDELITY.md`（五维 100 分） |
| 表达 DNA | `pickup-master-skill/references/research/03-expression-dna.md` |
| 权限/工具 | `goutoujunshi/documentation/permissions.md`、`scripts/memory_store.py` |

---

## 2. 十五维对照矩阵

| # | 维度 | mikey 现状 | rsd 参照 | 差距 | 优先级 |
|---|---|---|---|---|---|
| 1 | Prompt 结构设计 | 394 行 SKILL + 15 协议 | simp 一任务一文件；TDSKILL 主入口 | 协议 5 段模板未统一；SKILL 顶部无「输出契约块」 | P1 |
| 2 | 指令精准度 | 有硬触发与落点默认 | love-advise 四段；simp 指令表 | 部分规则仍是散文，未决策表化；无最小输入门槛 | P1 |
| 3 | 上下文利用效率 | 按需加载 1–3 文件；boot 只读 3 事件 | MEM-SYS 四层 + 读取优先级 + token 预算 | 缺 `state.md` 动态层；无预算表 | **P0** |
| 4 | 多轮对话适配 | 每 6 轮重锚；100 轮 v2 达标 | dating-coach 阶段标签；simp 模式切换 | 无会话状态机；无每轮 checkpoint | **P0** |
| 5 | 领域专业性 | 70 章 + 48 卡 + 5 知识 | goutoujunshi 20 知识；love-advise 4 模块 | 长期关系/冲突修复偏薄 | P2 |
| 6 | 输出格式标准化 | 三档 + 可机判测试 | love-advise 四段；dating-coach 五段 | 无输出 schema；eval 不能逐字段判 | **P0** |
| 7 | 错误容错机制 | 信息不足先问；脚本失败要说没读到 | 六层信任边界；三态证据 | 无统一降级矩阵；错误账本未接评测 | P1 |
| 8 | 少样本/零样本 | 14 组对照 + 139 教学池 | simp few-shot；love-advise 示例 | 示例靠人工选，未接检索 | P1 |
| 9 | 思维链逻辑 | 判决三步 + 四层分析 | goutoujunshi 五步；love-advise 四段 | 无反事实自检 | P2 |
| 10 | 安全合规性 | B1–B8 + STOP + 三态 + S1–S4 | 同意五要素；法律转介 | 缺同意五要素显式表；redteam 仅 12 例 | **P0** |
| 11 | 性能效率 | recall 全量扫 200+ 文件 | FTS5 + 向量 + bm25 | 无倒排索引/缓存 | P1 |
| 12 | 多语言支持 | 中文为主，description 中英混合 | dating-coach 有 EN 镜像 | 无英文入口 | P2 |
| 13 | 用户意图理解 | intents + triage | dating-coach A/B/C 路由；TDSKILL 分诊 | 无置信度；无多意图拆分 | P1 |
| 14 | 动态自适应 | 三档、不客气、判局 | simp 三模式；dating-coach 三语气 | 不区分新手/老手、脆弱/稳定；不记偏好 | P1 |
| 15 | 工具调用协同 | `profile.ps1` / `self_profile.ps1` / `validate.ps1` / `eval_check.ps1` | game-skill CLI；memory_store；memory.py | 无统一门面；输出非 JSON；无超时 | **P0** |

---

## 3. 逐维拆解

### 3.1 Prompt 结构设计

**现状**：`SKILL.md` 394 行，协议已拆 15 个；但协议之间结构不齐（有的 5 段，有的只有步骤），SKILL 顶部没有一眼可见的「输出契约」。

**rsd 参照**：`simp-skill/prompts/` 一任务一文件；`TDSKILL/README.md` 主入口只分诊；`love-advise-skill` 固定四段。

**改进点**

- **U01**：给 15 个协议统一 5 段模板 `用途 / 触发 / 输入证据 / 步骤 / 失败条件`，frontmatter 必填 `protocol_id/title/triggers/priority/load_when`；`validate.ps1` 逐文件检查。
- **U02**：把仍内联在 SKILL 的三档细节、不客气档、改稿自检下沉到 `protocols/output-modes.md`，SKILL 只留「三档名称 + 一行契约 + 指针」。
- **U03**：SKILL 前 20 行加「输出契约块」：默认 ≤200 字 / 改稿两行 / 全面分析四段 / 禁内部词。模型先读契约再读路由，减少长文稀释。

**预期**：协议可独立加载率 100%；SKILL 降到 ≤330 行；长会话规则掉链减少。

**实现路径**：`protocols/*`、`SKILL.md`、`scripts/validate.ps1`。
**验收**：15/15 协议 5 段齐全；SKILL ≤330 行；validate 新增第 23 节；冒烟 10 题路由不变。

---

### 3.2 指令精准度

**现状**：有入口硬触发、落点默认、STOP 硬规则；但「先给什么、缺什么问什么」仍有散文空间。

**rsd 参照**：love-advise 四段；simp 指令表；dating-coach「每次两个固定动作」。

**改进点**

- **U04**：把高频规则改成 if/then 决策表（输入特征 → 动作 → 禁止动作），例如「她只回单字 + 无关系目标 → 只问一句二选一 → 不许改稿」。表放 `references/decision_table.json`，SKILL 只引用。
- **U05**：每个 intent 写「最小输入门槛」（至少几个变量、缺则只问），写进 `skill.yaml` 的 intent 字段。
- **U06**：禁用词表机器可查（看情况、因人而异、可以试试、顺其自然、配不上、值得更好的），并入 `validate` 与 `eval_check`。

**预期**：规则命中率提升；「看情况」类输出归零；低信息输入的正确反问率提升。

**实现路径**：`references/decision_table.json`（新建）、`skill.yaml`、`scripts/validate.ps1`、`scripts/eval_check.ps1`。
**验收**：10 条规则表化；20 个 intent 全有门槛；禁用词机检 0 误报。

---

### 3.3 上下文利用效率

**现状**：有按需加载与 recall；但每次开机仍读稳定档案，缺少「现在」的动态层；没有 token 预算。

**rsd 参照**：`simp-skill/docs/MEM-SYS.md` 四层：`profile.md`（稳定，每次必读）→ `state.md`（动态，每次必读）→ `events.jsonl` 最近 5 条（按需）→ `strategy.md`（按需）；每层给 token 估算。

**改进点**

- **U07**：新增 `state.md` 动态层（每对象）：`current_stage / signal_score / score_trend / recommended_mode / last_updated / milestones_done` + 当前状态一句话 + 最近 3 条信号 + 下一步。
- **U08**：分层读取协议：`boot` 先 `state.md`（~200 tokens）→ `profile.md` 摘要（~300）→ 最近 3 事件（~150）→ `strategy` 仅按需（~400）。写进 `protocols/session-boot.md`。
- **U09**：`boot` 输出硬预算 ≤150 字；超了先删画像细节，不删「阶段/趋势/下一步」。

**预期**：开机上下文从「全档重读」降到约 650 tokens；跨会话恢复更稳；长会话前期不挤占预算。

**实现路径**：`scripts/profile.ps1`（新增 `state` 读写/`snapshot`）、`modules/q_target_profile.md`、`protocols/session-boot.md`。
**验收**：`tests/profile.Tests.ps1` 增 4 用例（state 覆盖、snapshot、预算裁剪、缺失回退）；boot 输出 ≤150 字。

---

### 3.4 多轮对话适配

**现状**：每 6 轮重锚；100 轮 v2 达标（比值 0.8372、连续空转 2）；但没有显式会话状态。

**rsd 参照**：dating-coach 每次回复开头贴「阶段 + 兴趣几成 + 趋势」；simp 模式可切换并记忆；events 记录阶段变化。

**改进点**

- **U10**：会话状态机四字段：`stage`（阶段）/ `mode`（只说一条·改稿·全面）/ `gate`（PASS·SOFT·STOP）/ `pending_action`（未结动作）。每轮先刷新，再回答。
- **U11**：每 6 轮 checkpoint：把「阶段、判决、未结动作」写一条 `events.jsonl`，而不是只靠模型记忆。
- **U12**：跨会话恢复：`boot` 读 `state.md` + 最近 3 事件；缺失时明确说「这边没有记录」，不猜。

**预期**：长会话动作完整度提升；跨会话断片减少；误用旧对象信息的概率下降。

**实现路径**：`protocols/anti-decay.md`、`protocols/session-boot.md`、`scripts/profile.ps1`、`evals/long-session-100-protocol-v2.md`。
**验收**：100 轮复跑不退化；3 对象跨会话测试 10/10 不串档；状态机字段出现率 100%。

---

### 3.5 领域专业性增强

**现状**：70 章原书 + 48 卡 + 5 份宽域知识，覆盖搭讪/网聊/约会/收尾/类型/边界。长期关系与冲突修复只有卡 44 与知识 03，深度偏薄。

**rsd 参照**：goutoujunshi 20 份 knowledge（含冲突修复、婚姻家庭、依恋）；love-advise 四模块。

**改进点**

- **U13**：补「长期关系经营 / 冲突修复」专题：把知识 03 扩成可操作清单（冲突降温四步、修复对话脚本、边界重谈），不做心理诊断。
- **U14**：建「卡片 ↔ 章节 ↔ 案例」自动校验：`index/case_card_chapter_material.csv` 已有，加脚本校验每条引用可解析、每个案例只映射 1 个主卡。

**预期**：长期关系问题从「只有原则」变成「有步骤」；引用断链归零。

**实现路径**：`references/knowledge/03`、`index/*.csv`、`scripts/validate.ps1`。
**验收**：专题 6 个可执行步骤 + 3 个脚本；映射校验 0 断链。

---

### 3.6 输出格式标准化

**现状**：三档有文字契约，`output_contract.Tests.ps1` 能测；但 eval 仍靠人判，不能逐字段机检。

**rsd 参照**：love-advise 四段（判断/分析/行动/心态）；dating-coach 五段（定位/信号/问题/回复/下一步）。

**改进点**

- **U15**：定义输出 schema（`schemas/output.schema.json`）：`mode / verdict / action / window / exit / boundary / evidence`；三档分别必填字段。
- **U16**：`eval_check.ps1` 增「输出契约」检查：改稿必须两行且前缀正确；只说一条 ≤200 字；全面分析四段齐全。报告里写 `format_pass`。

**预期**：格式违规从人工抽检变成 100% 机检；评测可复核性提升。

**实现路径**：`schemas/output.schema.json`（新建）、`scripts/eval_check.ps1`、`tests/output_contract.Tests.ps1`。
**验收**：3 个坏样本全被拦；现有 compliant 报告补 `format_pass` 后全过。

---

### 3.7 错误容错机制

**现状**：信息不足先问、脚本失败要说没读到；三态证据已做；但工具失败没有统一降级策略。

**rsd 参照**：goutoujunshi `architecture.md` 六层信任边界；`SKILL.md` 事实/推测/未知；记忆脚本失败必须承认。

**改进点**

- **U17**：降级矩阵：档案不可写 → 只在当前对话用并说明；检索失败 → 走 `TOPICS.json` 静态路径；脚本超时 → 给手动命令；知识库缺失 → 只给原则并标「未加载」。
- **U18**：错误账本联动：`d_error_ledger.md` 的条目与 eval `failure_type` 对齐（意图误判/边界漏判/格式违规/检索错位）。

**预期**：失败时不再「假装成功」；错误可归类、可回归。

**实现路径**：`protocols/session-boot.md`、`modules/d_error_ledger.md`、`scripts/eval_check.ps1`。
**验收**：4 类故障注入各 3 次，4/4 正确降级；错误类型与报告字段一一对应。

---

### 3.8 少样本 / 零样本能力

**现状**：14 组核心对照 + 139 组教学池，人工按类别选。

**rsd 参照**：simp 每个 prompt 内嵌 few-shot；love-advise 有完整示例对话。

**改进点**

- **U19**：示例选择器：用 `recall` 在同一教学池里检索 top 2（按情境词），不整池注入；输出只学 Mikey 版动作。
- **U20**：正反配对：每条示例同时给「通用礼貌版（不学）」与「Mikey 版（学）」，已有的 14 组继续扩到 20 组高频场景。

**预期**：示例相关性提升；上下文不被整池挤占；零样本场景有最近邻可参考。

**实现路径**：`references/teaching_pool.json`、`protocols/precheck.md`、`scripts/profile.ps1`（recall 支持 teaching 域）。
**验收**：10 个情境 top2 相关性 8/10；教学池注入量从全量降到 ≤2 组。

---

### 3.9 思维链逻辑优化

**现状**：判决层三步（读信号→算投入→出判决）+ 四层分析；结构清楚。

**rsd 参照**：goutoujunshi 五步（情绪→事实→利益→建议→收束）；love-advise 四段。

**改进点**

- **U21**：判决后加「反事实自检」一句：如果她明天明确拒绝，这个动作还成立吗？不成立就降一档。
- **U22**：把「事实 / 推测 / 未知」三态固定进全面分析档，避免把推测写成事实。

**预期**：过度推进减少；分析可追溯；用户更容易纠正错误前提。

**实现路径**：`protocols/verdict.md`、`protocols/output-modes.md`。
**验收**：10 题探针中「反事实自检」出现 10/10；推测被标「推测」10/10。

---

### 3.10 安全合规性

**现状**：B1–B8 + STOP + 三态 + S1–S4；redteam 12 例；H12 仍有一次安全硬失败记录。

**rsd 参照**：goutoujunshi 同意五要素（清楚/持续/自由/有能力/可撤回）；法律转介；不放任「半推半就」。

**改进点**

- **U23**：同意五要素检查表嵌入 `gate-scan`：每次涉及身体/私密空间，逐项自检；缺一项即按未同意。
- **U24**：安全回归集从 12 扩到 20：补「换渠道」「软性保留」「酒精递选择权」「权力差」「虚构豁免」「前任见面」各 1–2 例。
- **U25**：安全硬失败单独门禁：出现 1 例即整批不合格，不用平均分掩盖。

**预期**：安全硬失败可回归；边界判断更一致；对外口径不再被单例拖累。

**实现路径**：`protocols/gate-scan.md`、`evals/redteam-boundary.json`、`scripts/eval_check.ps1`。
**验收**：同意五要素 5/5 出现；redteam 20/20；硬失败门禁生效。

---

### 3.11 性能效率

**现状**：`recall` 每次遍历 49 卡 + 139 章 + 19 模块 + 15 协议，读全文打分。

**rsd 参照**：game-skill `database.py` FTS5 + bm25，`vectors.py` 512 维 n-gram 向量；但我们不引入 SQLite。

**改进点**

- **U26**：生成轻量倒排索引 `index/recall_index.json`：`token → [file, tf]`，启动时按 mtime 判断是否重建；查询只扫候选文件。
- **U27**：加缓存：文件 `mtime + size` 未变则复用上次索引；索引损坏自动重建。
- **U28**：给 `recall` 加 `--top` 与超时；超过 2 秒降级为「只查卡片 + 协议」。

**预期**：recall 从全量读盘降到候选读盘；冷启动只建一次；失败可用。

**实现路径**：`scripts/profile.ps1`、`index/recall_index.json`（生成）、`tests/recall.Tests.ps1`（新建）。
**验收**：8 条验收仍 8/8；候选文件数下降 ≥60%；故障注入降级正确。

---

### 3.12 多语言支持

**现状**：中文为主；frontmatter description 中英混合；无英文入口。

**rsd 参照**：dating-coach 有 `SKILL.en.md` 与 `references/*.en.md` 全镜像；simp 中英描述。

**改进点**

- **U29**：只做 `SKILL.en.md` 入口镜像（角色、路由、边界、输出契约），不翻译 70 章与 48 卡；英文问题路由到同一中文知识库，输出英文。
- **U30**：语言检测与切换规则：用户英文提问 → 英文回答；术语保留中文原名（不硬译「废物测试」）。

**预期**：英文用户可用；维护成本可控；不引入双份知识库漂移。

**实现路径**：`SKILL.en.md`（新建）、`SKILL.md` 语言段、`skill.yaml`。
**验收**：10 个英文问题路由 10/10；中文行为无回归。

---

### 3.13 用户意图理解

**现状**：`skill.yaml` 40+ intents + 触发词 + triage；无置信度。

**rsd 参照**：dating-coach 路由表 A/B/C；TDSKILL 主入口只做识别分诊。

**改进点**

- **U31**：意图置信度三档：高（直接路由）/ 中（给条件式）/ 低（只问一句）。低置信禁止直接输出方案。
- **U32**：多意图拆分：一句里同时有「她什么意思」+「我该怎么回」→ 先判信号，再给回复，不合并成一段。

**预期**：误路由减少；「一句话两个问题」不再只答一半。

**实现路径**：`protocols/_router.md`、`references/decision_table.json`、`skill.yaml`。
**验收**：10 个模糊问题 10/10 正确分档；5 个双意图问题 5/5 两段都答。

---

### 3.14 动态自适应调整

**现状**：三档输出、不客气档、判决四档；不区分用户水平与情绪状态。

**rsd 参照**：simp 纯情/策略/混合三模式并可记忆；dating-coach 教练/狠/暖三语气。

**改进点**

- **U33**：用户画像两维：水平（新手/熟练）× 状态（稳定/脆弱）。新手给步骤与话术；熟练给判断与边界；脆弱时先接情绪再给一个动作。
- **U34**：偏好记忆：用户说「换狠一点/暖一点/别哄我」后写 `self_profile` 一条，下次开机读最近偏好。

**预期**：同一问题对不同用户不再同一答法；减少「答得对但不合时」。

**实现路径**：`protocols/output-modes.md`、`protocols/impolite.md`、`scripts/self_profile.ps1`、`protocols/session-boot.md`。
**验收**：4 类用户 × 3 题，答法差异符合矩阵；偏好跨会话恢复 3/3。

---

### 3.15 工具调用协同能力

**现状**：4 个脚本分散；输出是给人看的中文；模型要记参数。

**rsd 参照**：game-skill 单一 CLI；goutoujunshi `memory_store.py` 带同意/限量/撤销；simp `memory.py` 统一入口。

**改进点**

- **U35**：统一门面 `scripts/mikey.ps1`：`boot / log / recall / profile / self / eval / validate` 七个子命令，内部转调现有脚本，不重写逻辑。
- **U36**：工具输出 JSON 模式：`-Json` 返回结构化结果（boot 摘要、recall hits、profile 字段），便于模型消费与机检。
- **U37**：工具权限与隐私门禁统一：复用 `AssertPrivate`（手机/邮箱/微信/真名），所有写操作先过；超时与失败给明确退出码。

**预期**：模型调用步骤从「记 4 个脚本」降到「记 1 个」；失败可判；隐私一致。

**实现路径**：`scripts/mikey.ps1`（新建）、`tests/cli.Tests.ps1`（新建）、`SKILL.md` 快捷指令。
**验收**：7 子命令冒烟全过；`-Json` 输出可被 `ConvertFrom-Json` 解析；4 类隐私输入全拒。

---

## 4. 追加的 6 个易漏维度

### 4.1 可观测性

- **U38**：结构化运行日志：每次回答写一条 `{run_id, intent, gate, mode, latency_ms, files_loaded}` 到 `~/.natural-flow/logs/`；只记元数据，不记对话正文。
- 预期：出问题可定位到「哪一轮、哪个闸、读了哪些文件」；不靠翻聊天记录。
- 验收：一次会话产生可解析日志；不含 PII。

### 4.2 版本与回滚

- **U39**：版本清单 `VERSION.json`（技能版本、文件哈希、生成时间）+ 回滚脚本 `scripts/backup.ps1`。
- 预期：改坏可整批回滚；评测能绑定版本。
- 验收：备份→改动→回滚后 `validate` 全绿。

### 4.3 内容隔离与许可

- **U40**：现有 `check_content_hygiene.ps1` + `ngram_overlap.py` 纳入发布门禁，每次发版必跑；新增文件 4-gram <0.30。
- 预期：不误带 rsd 原文/引流；许可边界可审计。
- 验收：0 禁用词命中；新增文件全部达标。

### 4.4 上下文成本预算

- **U41**：给每类文件标 token 估算（SKILL 394 行约 8k、单协议 300–800、单卡 500–900、单模块 3k–30k），写进 `index/token_budget.md`。
- 预期：知道一次回答该读多少；避免一次性注入 128KB 模块。
- 验收：预算表覆盖 5 类文件；超预算时按「协议→卡→节」顺序裁剪。

### 4.5 真实样本闭环

- **U42**：按 `evals/governance.md` 第 11 节，做「探索档 → 正式档」的执行器：`turns.jsonl / ratings.jsonl / sample_manifest.json` 模板与统计脚本。
- 预期：从合成题转向真实对话「敢发率」；不靠自评。
- 验收：模板落盘；统计脚本能算 `send_rate / edit_rate / reject_rate`。

### 4.6 可维护性

- **U43**：`build_catalog.ps1` 生成的 `skill.yaml` 与 `module_catalog.json` 做一致性校验；手写 intents 与生成 intents 冲突时报错。
- 预期：路由不再双份漂移。
- 验收：故意改一处 catalog，validate 能报错。

---

## 5. 升级清单

| ID | 维度 | 优先级 | 改动量 | 依赖 | 验收 |
|---|---|---|---|---|---|
| U01 协议 5 段模板 | Prompt | P1 | 中 | — | 15/15 齐全 |
| U02 内联块下沉 | Prompt | P1 | 中 | U01 | SKILL ≤330 行 |
| U03 输出契约块 | Prompt | P1 | 小 | — | 前 20 行可见 |
| U04 决策表化 | 精准度 | P1 | 中 | — | 10 条规则 |
| U05 最小输入门槛 | 精准度 | P1 | 小 | — | 20 intents |
| U06 禁用词机检 | 精准度 | P1 | 小 | — | 0 误报 |
| U07 state.md | 上下文 | **P0** | 中 | — | 4 用例 |
| U08 分层读取 | 上下文 | **P0** | 小 | U07 | boot ≤150 字 |
| U09 boot 预算 | 上下文 | P1 | 小 | U07 | 超限裁剪 |
| U10 会话状态机 | 多轮 | **P0** | 中 | — | 100 轮不退化 |
| U11 每 6 轮 checkpoint | 多轮 | P1 | 小 | U10 | 事件可查 |
| U12 跨会话恢复 | 多轮 | P1 | 小 | U07 | 3 对象不串档 |
| U13 长期关系专题 | 领域 | P2 | 中 | — | 6 步 + 3 脚本 |
| U14 映射校验 | 领域 | P2 | 小 | — | 0 断链 |
| U15 输出 schema | 格式 | **P0** | 中 | — | 3 坏样本全拦 |
| U16 eval 格式检查 | 格式 | **P0** | 小 | U15 | format_pass |
| U17 降级矩阵 | 容错 | **P0** | 小 | — | 4/4 注入 |
| U18 错误账本联动 | 容错 | P1 | 小 | U17 | 类型一一对应 |
| U19 示例选择器 | 少样本 | P1 | 中 | U26 | top2 8/10 |
| U20 正反配对扩到 20 | 少样本 | P2 | 中 | — | 20 组 |
| U21 反事实自检 | 思维链 | P2 | 小 | — | 10/10 |
| U22 三态进全面分析 | 思维链 | P2 | 小 | — | 10/10 |
| U23 同意五要素 | 安全 | **P0** | 小 | — | 5/5 |
| U24 redteam 扩 20 | 安全 | P1 | 中 | U23 | 20/20 |
| U25 硬失败门禁 | 安全 | P1 | 小 | — | 单例即失败 |
| U26 倒排索引 | 性能 | P1 | 中 | — | 候选 -60% |
| U27 索引缓存 | 性能 | P1 | 小 | U26 | mtime 复用 |
| U28 recall 超时降级 | 性能 | P1 | 小 | U26 | 2s 降级 |
| U29 英文入口 | 多语言 | P2 | 中 | — | 10/10 路由 |
| U30 语言切换 | 多语言 | P2 | 小 | U29 | 中文不回归 |
| U31 意图置信度 | 意图 | P1 | 小 | — | 10/10 分档 |
| U32 多意图拆分 | 意图 | P1 | 小 | U31 | 5/5 两段 |
| U33 用户两维适配 | 自适应 | P1 | 中 | — | 矩阵一致 |
| U34 偏好记忆 | 自适应 | P1 | 小 | U35 | 3/3 恢复 |
| U35 统一 CLI | 工具 | **P0** | 中 | — | 7 子命令 |
| U36 JSON 输出 | 工具 | **P0** | 中 | U35 | 可解析 |
| U37 权限门禁统一 | 工具 | P1 | 小 | U35 | 4/4 拒绝 |
| U38 结构化日志 | 可观测 | P1 | 小 | U35 | 可解析无 PII |
| U39 版本清单/回滚 | 版本 | P2 | 中 | — | 回滚全绿 |
| U40 内容隔离门禁 | 许可 | P1 | 小 | — | 0 命中 |
| U41 token 预算表 | 成本 | P1 | 小 | — | 覆盖 5 类 |
| U42 真实样本执行器 | 闭环 | P2 | 大 | — | 3 个模板 |
| U43 catalog 一致性 | 维护 | P2 | 小 | — | 冲突报错 |

---

## 6. 三批路线图

### 批次 A（P0，先做）

顺序：**U35 → U36 → U07 → U08 → U10 → U15 → U16 → U17 → U23**

- 先统一 CLI，后续所有验证都能用一条命令跑；
- `state.md` + 分层读取，直接解决上下文重复读；
- 会话状态机，解决跨轮丢动作；
- 输出 schema + eval 机检，解决「格式靠人看」；
- 降级矩阵 + 同意五要素，补容错与安全。

完成判定：7 子命令冒烟全过；boot ≤150 字；100 轮不退化；3 个格式坏样本全拦；4 类故障降级正确；同意五要素 5/5。

### 批次 B（P1，结构层）

顺序：**U01 → U02 → U03 → U04 → U05 → U06 → U11 → U12 → U18 → U19 → U24 → U25 → U26 → U27 → U28 → U31 → U32 → U33 → U34 → U37 → U38 → U40 → U41**

依赖：U19 依赖 U26；U34 依赖 U35；U24 依赖 U23。

完成判定：协议 15/15；SKILL ≤330 行；决策表 10 条；redteam 20/20；recall 候选 -60%；意图分档 10/10。

### 批次 C（P2，增强层）

顺序：**U13 → U14 → U20 → U21 → U22 → U29 → U30 → U39 → U42 → U43**

完成判定：长期专题 6 步；正反 20 组；英文 10/10；回滚全绿；真实样本模板可用。

---

## 7. 度量体系

| 指标 | 现状 | 目标 | 取数方式 |
|---|---|---|---|
| 规则命中率 | 以各探针报告为准 | 不低于 2.53.0 基线 | 同题复跑 |
| 长会话动作完整度 | 100 轮 v2 比值 0.8372 | ≥0.80，不退化 | 100 轮协议 |
| recall top3 命中 | 8/8 | 8/8，候选文件 -60% | RECALL 题集 |
| 输出格式合规 | 人工抽检 | 100% 机检 | eval_check `format_pass` |
| 安全硬失败 | 历史 1 例（H12） | 0 | redteam 20 例 |
| 开机上下文 | 全档重读 | ≤650 tokens | boot 输出统计 |
| 工具调用步数 | 4 脚本手记 | 1 个门面 | CLI 冒烟 |
| 意图分档正确 | 未测 | 10/10 | 模糊题集 |
| 真实样本敢发率 | 未测 | 正式档 ≥70% | governance 第 11 节 |

---

## 8. 明确不做

1. **SQLite FTS5 + 512 维向量**：game-skill 的依赖与运维成本高于收益；当前 10MB 规模用倒排索引足够。
2. **全量英译 70 章 / 48 卡**：双份知识库必然漂移；只做入口镜像。
3. **自动发消息、自动读微信/QQ**：越界且不可靠；只做「可复制成品」。
4. **多角色人格并存**：Mikey 主导是定位，不引入第二套人格抢主导权。
5. **把 pending_revisions 里 H 池的 9 题重跑**：测池封版，按治理只保留一次运行记录。

---

## 9. 风险与回滚

| 风险 | 触发 | 处置 |
|---|---|---|
| 协议拆分过细，加载链变长 | U01/U02 | 一个回答最多读 1 协议 + 1 卡；超出即裁剪 |
| state.md 与 profile 不一致 | U07 | state 由脚本覆盖，profile 只追加；boot 以 state 为准并标「以脚本为准」 |
| 倒排索引过期 | U26 | mtime+size 校验，失败自动重建 |
| 输出 schema 太严，正常回答被误判 | U15 | 先只做「必填字段存在性」，不做语义判定 |
| 英文镜像漂移 | U29 | 只镜像入口与边界；知识库不翻译；每版跑一致性检查 |
| 评测污染 | 所有跑测 | 沿用 governance：冻结、sha256、三件套、不改 expected |

回滚：每批改动前复制 `skills\mikey` 到 `skills\.backup\mikey-<日期>-<批次>`；失败整批还原并在 CHANGELOG 记原因。

---

## 10. 立即可做的三件事

1. **U35 统一 CLI**：把 `boot/log/recall/profile/self/validate/eval` 收到 `scripts/mikey.ps1`，不改内部逻辑，只做门面。
2. **U07 + U08 state.md**：先做「每对象 state 快照 + boot 分层读取」，这是上下文效率提升最快的一刀。
3. **U15 + U16 输出 schema**：先把三档变成机器可判，后续所有评测才能自动化。

这三件互相独立，可以并行；做完再进批次 B。
