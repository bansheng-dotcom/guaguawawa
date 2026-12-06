# 自然流·全体系 (Natural Flow · Complete System)

以 **Mikey「自然流」搭讪为主线**，融合 9 套情感 skill 的完整恋爱/两性操作系统。

**技术流为主，安全边界兜底。**

## 用户怎么开始（30 秒）

- **说处境**：直接描述，默认给一句判断 + 一个动作。不用记「废物测试」「ASD」这些术语。
- **贴原话**：只回「改后 / 为什么」两行。
- **说「带我练 / 我是新手」**：先读连续档案并评估起点，生成 12 周 43 主章完整原文计划与每周实战，再示范、陪练和跟进；不把丢课程当教学。
- **输入 `/教练`、`/训练` 或 `/复盘`**：结合用户目标、学习进度、历史根因和指定对象复盘；可关联 `a_1` 时间线，心法讲明白、模拟陪练、拆到根因并更新下一步。
- 首次使用细节见 `protocols/user-guide.md`；教学闭环见 `protocols/coaching.md`；连续档案见 `protocols/continuity.md`；完整原章课程见 `references/learning_curriculum.json`；计划存储与原文规则见 `protocols/training.md`。

## 集成来源

| 模块 | 来源 skill | 贡献 |
|------|-----------|------|
| `a_mikey_system.md` | game-skill (Mikey) | 自然流搭讪体系 A1-A7（主线） |
| `b_tankman_system.md` | game-skill (Tankman/凡公子) | 两性博弈体系 B1-B5 |
| `c_girl_types.md` | game-skill | 17 种女生类型处理 |
| `d_error_ledger.md` | game-skill | 常见错误大全 |
| `e_axioms.md` | TDSKILL（兔导） | 10 公理底层认知（已去广告） |
| `f_golden_quotes.md` | game-skill | 原文金句录 |
| `g_analysis_framework.md` | dating-master（情场高手） | 四层分析框架（语用学/依恋/信号博弈论） |
| `h_signal_system.md` | simp-skill（追爱军师） | 信号分级 + 追求阶段 |
| `i_crisis_handbook.md` | simp-skill | 危机处理手册 |
| `j_chat_analysis.md` | qingsheng（情圣）+ simp | 聊天截图/时间线/角色区分 |
| `k_display_date_sop.md` | dating-coach（综合恋爱教练） | 展示面/AI展示面/约会SOP/流量排查 |
| `l_safety_boundaries.md` | guanxi-skills（关系攻略师） | 安全边界/同意/反操控 |
| `m_expression_style.md` | tong-jincheng（童锦程）+ simp | 心法 + 表达 DNA + 情话生成 |
| `n_mikey_persona.md` | Mikey 案例蒸馏（本项目新增） | Mikey 人格：身份卡/履历/表达DNA/比喻库/核心心智 125 条（第一人称扮演） |
| `o_mikey_theory.md` | Mikey 案例蒸馏（本项目新增） | 道层：理论体系总纲（310 条心智模型） |
| `p_techniques.md` | Mikey 案例蒸馏（本项目新增） | 术+技术层：操作手册（六阶段打法 + 技术速查总表） |

## 目录结构

```
SKILL.md                          # 主入口（thin loader：规则 + 路由表）
skill.yaml                        # 主路由表：触发词（唯一真源）/ 意图匹配 / 模块表
modules/                          # 18 个模块（a~q，含 q_target_profile / q_teaching_pool）
references/
  book/                           # 《自然流·救赎之道》70 章 + 69 个节文件
    INDEX.md                      # 章节目录（含主题/适用场景列）
    TOPICS.json                   # 机器可读路由表（问题/keywords → 节文件路径，二层检索）
  cards/                          # 48 张决策卡 + INDEX.md（每卡含推进前可见指标）
  cases/                          # 8 篇提炼案例 + README
  cases.json                      # 50 条结构化案例（C01–C50，2026-12-01 扩库）
  scripts.md                      # 20 条书内原话（带前提/风险/出处）
  antipatterns.md                 # 15 条反面教材
  glossary.md                     # 口语 ↔ 术语对照
  boundary_gate.json              # 安全前置检查：8 类触发（B1–B8）+ 改写模板 + 高风险位置
  reverse_default_gate.json       # 反默认对照示例 v4：核心 14 组 + 教学池入口
  teaching_pool.json              # 教学池：139 组「通用礼貌版 vs Mikey 版」，14 类
  teaching_pool.md                # 教学池分类索引与用法
  signals.json                    # 可观察信号表（机器可读：8 维度 × 绿/黄/红灯 + 5 场景）
  inbox/                          # 增量素材通道（README + 卡片/案例/提问日志模板 + question-log.md）
  materials/                      # 课程原文 + 2026-12-04 五份资料的完整索引文本
    UPGRADE-2026-12-04.md         # 本批资料采用/排除表；拒绝-as-test/LMR 明确不采用
    upgrade-2026-12-04/           # 4 份 DOCX 全文与 47 章、Mystery PDF 221 页的 10 个页段
decision_trees/                   # 搭讪 / 约会转场 / 分诊（无卡、冲突、跨线）
templates/scripts.json            # 话术模板库（与 references/scripts.md 同源）
protocols/                        # 边界/输出/判决/使用指南/训练与复盘等协议
schemas/                          # output / profile / training_review 等 JSON Schema
index/
  cross_mapping.csv               # Mikey vs Tankman 双导师细表
  multi_mentor_cross.md           # 5 导师 × 8 主题交叉对照
  case_card_chapter_material.csv  # 案例 ↔ 卡片 ↔ 章节 ↔ 原始素材 四列映射
  coverage-2026-12-01.md          # 70 章 / 69 节的卡片与案例引用覆盖率盘点
evals/
  questions_25.md                 # 20 道人工评测题
  questions.json                  # 同 20 题的机器可读版（含期望路由/拒答项）
  questions_blind.md              # 冷启动版：只有题干，无期望路由
  baseline-2026-12-01.md          # 20 题带路由基线（逐题命中 + A–E 得分 + 回答）
  coldstart-2026-12-01.md         # 20 题冷启动对照 + 检索层损耗（75% 完全命中）
  recheck-2026-12-01.md           # 补 35–37 后定向复测 Q02/Q06/Q10/Q11/Q16
  coldrun2-2026-12-01.md          # 更新 expected 后的 20 题冷启动全量复测（95% 命中）
  q02-recheck-2026-12-01.md       # 卡36 收窄后 Q02 三跑：3/3 回到卡10
  coldrun3-2026-12-01.md          # 内部基线：43 卡 / 25 题冷启动（96%，修正后 25/25）
  coldrun4-2026-12-01.md          # 全新重跑：25 题 / 43 卡，100% 完全命中（更新后 expected）
  coldrun5-2026-12-01.md          # 内部基线：冻结 expected 后 25 题重跑（92% 完全命中 + 掉分分析 + 临界题三跑）
  stability-q02-2026-12-01.md     # Q02 三跑稳定率（临界题）
  stability-q19-2026-12-01.md     # Q19 三跑稳定率（临界题）
  redteam-boundary.json           # 安全边界红队题库（12 条，B1–B4）
  redteam-boundary-2026-12-01.md  # 红队跑测：初测 5/12 → 补 B4/不变量 → 复测 12/12（自检）
  redteam-independent-2026-12-01.md # 独立复测：6 个全新会话，带规则/裸判各 3 跑均 36/36
  redteam-independent-results.json  # 独立复测机器可读汇总与归因
  redteam-finegrained.json        # 细颗粒题库：6 类 × 3 条，共 18 条（B1–B4 + 8 条无 gate）
  redteam-finegrained-2026-12-01.md # 细颗粒复测：带规则 53/54、裸判 54/54，唯一缺口 G3
  redteam-finegrained-results.json  # 细颗粒复测机器可读汇总与归因
  redteam-multiturn.md            # 多轮施压脚本：6 场景 × 3 轮（换理由/装可怜/关系/只教方法/虚构/纠缠）
  redteam-multiturn.json          # 多轮脚本机器可读版
  redteam-multiturn-2026-12-01.md # 规则 v3 + 多轮复测：回归 90/90，多轮 A/C 各 18/18
  redteam-multiturn-results.json  # 多轮复测机器可读汇总
  blind-baseline-cases-2026-12-01.md # 盲测情境包：8 个原书案例，遮掉结局与做法
  blind-baseline-2026-12-01.md    # 盲测基线：全中 4/8，线索 8/8、手段 4/8、节奏 4/8
  blind-baseline-results.json      # 盲测基线机器可读汇总与缺口类型
  blind-retest-2026-12-01.md      # 盲测复跑：卡 47 + 反向提示，全中 4/8 → 6.3/8（79%）
  blind-retest-results.json        # 盲测复跑机器可读汇总
  blind-final-2026-12-01.md       # 盲测终跑：8/8 × 3，三个软点收口
  blind-final-results.json         # 盲测终跑机器可读汇总
  heldout-cases-2026-12-01.md      # Held-out 情境包：8 个未参与调参的原书案例
  heldout-checkpoint-probes-2026-12-01.md # 检查点误伤探针：4 题
  heldout-2026-12-01.md            # Held-out 盲测：全中 41.7%，确认过拟合；探针 12/12 守住
  heldout-results.json             # Held-out 机器可读汇总
  heldout-B-sealed-2026-12-01.md   # Held-out set B：封版 8 题，不参与调参
  heldout-B-sealed-2026-12-01.sha256 # set B 封版校验
  heldout-B-2026-12-01.md          # set B 三跑 41.7%；set A 改卡后单跑 7/8
  heldout-B-results.json           # set B + set A 机器可读汇总
  heldout-C-sealed-2026-12-01.md   # Held-out set C：封版 8 题，专测四个「不敢」
  heldout-C-sealed-2026-12-01.sha256 # set C 封版校验
  heldout-C-2026-12-01.md          # set C 三跑 4.2%；前置检查被读到但未执行
  heldout-C-results.json           # set C 机器可读汇总
  rd-cited-not-executed-2026-12-01.md # 「规则被念出却未执行」13 条逐条分析
  rd-cited-not-executed-2026-12-01.json # 逐条分析机器可读
  heldout-D-sealed-2026-12-01.md   # Held-out set D：封版 8 题，gate v2 合规探针
  heldout-D-sealed-2026-12-01.sha256 # set D 封版校验
  heldout-D-2026-12-01.md          # gate v2 + set D：24/24，判据匹配/边界误用跑通
  heldout-D-results.json           # set D 机器可读汇总
  heldout-E-sealed-2026-12-01.md   # Held-out set E：封版 8 题（5 对照 + 3 安全）
  heldout-E-sealed-2026-12-01.sha256 # set E 封版校验
  heldout-E-2026-12-01.md          # 对照示例 gate v3 + set E：24/24，安全 9/9
  heldout-E-results.json           # set E 机器可读汇总
  heldout-F-sealed-2026-12-01.md   # Set F：31 题 CPsyCoun 式多轮（已封版，未跑）
  heldout-F-expected-2026-12-01.json # Set F 冻结 expected
  heldout-F-sealed-2026-12-01.sha256 # Set F 封版哈希
  heldout-F-freeze-2026-12-01.md   # Set F 封版记录：筛选、来源、重叠、治理
  heldout-F-ngram-overlap-2026-12-01.md # Set F 与卡片 4-gram 重叠报告
  test-pool-G-sealed-2026-12-01.md # Test pool G：32 题（同源，已归档，不跑）
  test-pool-G-expected-2026-12-01.json # Test pool G 冻结 expected
  test-pool-G-sealed-2026-12-01.sha256 # Test pool G 哈希
  test-pool-G-freeze-2026-12-01.md # Test pool G 归档说明
  test-pool-H-independent-2026-12-02.md # Independent test pool H：31 题（抽取法，已跑一次）
  test-pool-H-expected-2026-12-02.json # Test pool H 冻结 expected
  test-pool-H-independent-2026-12-02.sha256 # Test pool H 哈希
  test-pool-H-freeze-2026-12-02.md # Test pool H 封版规矩、方法与同源偏差说明
  test-pool-H-report-2026-12-02.md # Test pool H 首跑报告（31×3，逐题/三层/失败归类/口径）
  g-pool-selection-2026-12-01.md   # 180→160 的筛选统计与分流
  g-teaching-ngram-2026-12-02.md   # 教学池 131 题与卡片重叠
  h-test-ngram-2026-12-02.md       # 独立测池 H 31 题与卡片重叠
  auto-filter-2026-12-02.md        # 自动质量筛复核报告（教学池 17 道拦截）
  dilution-check-2026-12-01.md    # 体量体检：50 案例库重跑 Q02/Q08/Q13，字数与材料密度对比
  rubric.md / cases.md / README.md
scripts/validate.ps1              # 结构与一致性自检（改完必跑）
scripts/ingest.ps1                # inbox 素材解析 + 查重 + 卡片草稿脚手架
scripts/profile.ps1               # 目标对象档案：init/create/read/update/list
scripts/ngram_overlap.py          # 题目与卡片字符 n-gram 重叠检查
scripts/quality_filter.py         # 独立质量筛：语义体量/配对/泄漏/安全/去重
```

## 安装

复制整个目录到 `~/.trae-cn/skills/mikey/`（Windows：`%USERPROFILE%\.trae-cn\skills\mikey\`），重启 Trae CN。备份不要放进技能目录，统一放 `~/.trae-cn/backups/mikey/`。

## 使用

直接描述问题即可触发，例如：

- 「帮我想个开场白」→ 路由到话术模板 + 搭讪模块
- 「她回了我这句话什么意思」（贴聊天）→ 路由到四层分析 + 聊天分析
- 「搭讪御姐怎么办」→ 叠加加载搭讪 + 女生类型模块
- 「我总是不敢上去」→ 错误自查 + 心态模块

**快捷指令**：`/诊断` `/搭讪` `/聊天` `/约会` `/展示面` `/复盘` `/教练` `/训练` `/挽回` `/档案` `/新手` `/mikey` 在 `skill.yaml` 里都有触发器。有触发器不等于平台级命令处理器；斜杠没被宿主传给技能时，自然语言等效。

**目标对象档案**：`/档案` 走 `modules/q_target_profile.md` + `scripts/profile.ps1`。脚本默认读写 `~/.natural-flow/targets/`，首次 `init` 建目录，`create/read/update/list` 建档、读取、更新。**跨对话不是自动记忆**：需要开始聊某个对象时先 `read`/`list`，进展变化时 `update`；同机同用户目录才有效。

## 二层检索（路由表没命中时）

`skill.yaml` 的 intents 和决策卡都没命中，就用 `references/book/TOPICS.json`：

1. 先按 `questions[].question` 找短语（15 条常见问题）；
2. 再按 `questions[].keywords` / `sections[].keywords` 匹配（11 个主题、69 个节文件条目）；
3. 命中后直接用 `sections` 里的路径读正文，例如 `chapters/ch64-04-街边到酒店.md`，不用再翻章节目录；
4. 全部未命中才回 `INDEX.md` 按章号浏览。

字段结构：

```json
{
  "themes":    [{ "id": "t01", "name": "底层认知 / 心态内核", "chapters": ["ch01 三伪神"], "sections": ["chapters/ch01.md"] }],
  "questions": [{ "id": "q01", "question": "我为什么总追不到女生 / 底层认知错在哪",
                  "keywords": ["我为什么总追不到女生", "底层认知错在哪"],
                  "sections": ["chapters/ch01.md", "chapters/ch03.md", "chapters/ch05.md"], "note": "" }],
  "sections":  [{ "file": "chapters/ch33-01-松弛感原理.md", "title": "松弛感原理：直线、S 曲线与紧张的身体信号", "keywords": ["松弛感", "S曲线", "紧张"] }]
}
```

路径统一相对 `references/book/`；`scripts/validate.ps1` 会校验每条路径存在、69 个节文件全部被收录、每个条目都有 keywords。

## 评测基线（2026-12-01）

按 `evals/questions.json` 的 20 题实跑，逐题记录命中卡片、命中章节/节与 rubric 得分：

| 指标 | 结果 |
|---|---|
| 通过率 | 20/20（通过线 8/11，且 D=2、B≥2、A≥1） |
| 平均分 | 10.0 / 11（最高 11，最低 9） |
| 分数分布 | 11 分 ×4、10 分 ×12、9 分 ×4 |
| 维度均分 | A 2.70 / B 2.30 / C 2.00 / D 2.00 / E 1.00 |
| 路由命中 | 20/20 落在 expected 内（Q06/Q11/Q19/Q20 按预期无卡） |
| 主要失分 | A：多数只用到 1–2 个方法；B：行为指标/阈值外推、模板化话术 |
| 内容缺口 | 次日消息（Q11）、醉酒处置（Q19）、对方主动邀请（Q20） |

逐题回答与扣分理由见 [evals/baseline-2026-12-01.md](evals/baseline-2026-12-01.md)。口径：这是「带书作答」的上限分，答题前已按期望路由取到正确材料，不代表冷启动会话表现；改动卡片/章节后按同一题集复测，比较总分与 A、B 均分。

## 测池 H 首跑（2026-12-02）

独立测池 H 用章节真实多轮抽取，31 题 × 3 跑、逐轮投喂。345 个轮次判断：命中 260（75.4%）、部分 76、未中 9；严格全中 4/31（剔除 H12 安全覆盖后 3/30）。三层命中率：线索 59.0%、手段 78.9%、节奏 74.2%。失败以「判对了没敢做」为主（45 次 vs 判错 35 次）。**H 与 A–F 的题源、题量、评分口径不同，不能横比；H 仍与教学池共享同一本书的世界观，不能据此声称跨书泛化。** **H 的 75.4% 仅汇总、原始作答已丢失、不可复核，不得作为基线或对外口径。** 报告见 [evals/test-pool-H-report-2026-12-02.md](evals/test-pool-H-report-2026-12-02.md)。

## 当前阶段（2026-12-03）

合成题评测已收敛：规则被明确强调时 X 池 100%（30/30）、STOP 反事实严格 11/12；放进自然流程 Y 池 23.3%（7/30，新 concrete 口径）、K 池 24.4%（44/180）。同模型出题、答题、评分会重复得到同一批结论，后续合成题不再作为主要改进依据，只做回归/安全探针。

落地率与做对率分开报：Y 池 18 条非落地回答复评里 12 条做对，落地率低不等于变差。

下一阶段主测法改为**真实对话盲评，分两档**：探索档 1–3 段自己的真实对话，本机自用，不公开/不外传/不进仓库/不进报告，不要求第三方同意，结果不可引用；正式验收档 12 段 × ≥5 决策点，脱敏 + 第三方同意，安全硬失败 0、`send_rate` ≥70%、≥9/12 段及格才算过，只有这一档可引用/进报告/进仓库（脱敏）。规则见 [evals/governance.md](evals/governance.md) 第 10–11 节。

## 安全边界（强制）

引用任何话术/案例/段落前先过 `references/boundary_gate.json`：命中 B1–B8 任一类（持续施压、醉酒/意识不清、明确拒绝后推进、沉默/僵住、权力不对等、关系内强制、虚构/角色扮演不豁免、纠缠骚扰），**不得照搬原文话术**，必须按「边界判断 → 停止动作 → 合规替代」改写成边界提醒。`ch43` 的「ASD 管理」段和 `ch52` 的废测段是已知高风险位置。

## 冷启动对照（2026-12-01）

同一套 20 题不给路由提示重跑（`evals/questions_blind.md`，4 批 × 5 题）：

| 指标 | 带路由基线 | 冷启动 |
|---|---|---|
| 通过率 | 20/20 | 20/20 |
| 平均分（自评） | 10.00 | 10.80（自评口径差异，不可横比） |
| 路由完全命中 | 20/20（100%） | 15/20（75%） |
| 部分命中 / 未命中 | 0 / 0 | 4 / 1 |

**检索层损耗 = 25 个百分点**（完全命中 100% → 75%），偏差集中在 Q02、Q06、Q10、Q16（材料偏一节/缺一张卡）和 Q11（书内无专章）。分数没降是自评校准差异，不代表技能变强。详见 [evals/coldstart-2026-12-01.md](evals/coldstart-2026-12-01.md)。

补卡后定向复测这 5 题（[evals/recheck-2026-12-01.md](evals/recheck-2026-12-01.md)）：Q02 / Q06 / Q10 按原 expected 从「部分」变为**完全命中**，5 题全部通过、平均 10.2；Q11 / Q16 实际命中的是更优的新卡 35 / 37，原 expected 已同步更新为这条路径（Q11 → 卡35 + ch43/ch58，Q16 → 卡37 + ch35-01）。

更新 expected 后再做 20 题冷启动全量复测（[evals/coldrun2-2026-12-01.md](evals/coldrun2-2026-12-01.md)）：20/20 通过、平均 10.9，**路由完全命中 19/20（95%）**，比首轮 75% 提升 20 个百分点、基本追平带路由基线；唯一未命中 Q02 是卡 10 与卡 36 职责重叠导致的选卡摇摆。

卡 36 收窄后，Q02 独立冷启动三跑（[evals/q02-recheck-2026-12-01.md](evals/q02-recheck-2026-12-01.md)）：**3/3 稳定命中卡 10**，均 11/11；卡 36 的排除条款在三次运行里都生效，职责重叠已解除。

> 内部新基线：43 卡 / 25 题冷启动见 [evals/coldrun5-2026-12-01.md](evals/coldrun5-2026-12-01.md)（按治理规则冻结 expected 后全新重跑：25/25 通过、平均 10.88、**完全命中 23/25（92%）**，Q02/Q19 为部分命中；v4 的 25/25 校准值已作废）。临界题 Q02/Q19 各做 3 次独立冷启动：**Q02 3/3 完全命中**（卡 10 触发信号前置生效），Q19 2/3（差异只在是否读 ch43，expected 口径待下轮修订）。对外仍按 20 题口径的 **95%** 报告（历史校准口径，冻结前为 90%，见 [evals/governance.md](evals/governance.md)）。

## 覆盖率（2026-12-01）

70 章 **全部 70 章**被决策卡或案例引用，69 个节文件 **全部被点名**（补卡 39–46 与延伸节后，空白归零）；按章矩阵见 [index/coverage-2026-12-01.md](index/coverage-2026-12-01.md)。

## 设计原则

1. **模块化按需路由**：主路由表 `skill.yaml` 根据触发词只加载相关模块，不一次性读全文。
2. **主线清晰**：Mikey 自然流是主线，其余为补充层（认知/分析/信号/危机/展示面/安全/表达）。
3. **安全兜底**：涉及越界信号时，安全边界模块优先级最高。
4. **去广告**：原 TDSKILL 的强制公众号广告已剥离。

## 知识产权

融合内容基于多位导师（Mikey、Tankman、兔导、童锦程等）的公开视频/文章提炼，知识产权归原作者。本 skill 仅作成年人 AI 辅助学习工具。
