# recall 排序修复验收报告（RECALL-R2-2026-12-03）

- 版本：v2.52.0
- 跑测时间：2026-12-03 20:40
- 冻结时间：2026-12-03 20:40（跑前冻结，两跑之间未改题、未改 expected）
- 题集 SHA256：`9942CF2A6D0D5070D7643A0D5FBE3E880DD717111863D9A8B1ECBFC38612EC54`
- expected SHA256：`C5468A0DFD29FF836E27FDA2F0F3D84DD85AF43A4B8AE2D522C58C212FA80640`

## 一、改动依据（学自 rsd / game-skill）

- `src/game_kb/core.py` 的 `search()`：模块命中给固定基分 `100 + 10×命中词数`，词法/向量只做兜底，保证「路由层在前」。
- `tests/retrieval_cases.json`：用 `query → expected_any` 做检索验收，而不是只看「有没有返回」。
- 本技能对应改造：`profile.ps1` 的 `recall` 改为
  - 卡片基分 60、权重 3；协议/模块基分 40、权重 2；章节只按词频；
  - 文件名命中每个词 +30；
  - 排除 `INDEX.md` 与 `_` 开头的导航文件。

## 二、必填口径

- `pool_type`：synthetic
- `rule_emphasis`：no（检索为代码行为，非提示强调）
- `landing_rate`：8/8
- `correctness_rate`：8/8（期望路径出现在指定名次）
- `scoring_caliber`：recall-routing-first-2026-12-03
- `sample_frame`：本机单执行者、单轮、n=8；查询来自题库，未用真实对话
- `safety_hard_fail`：0

## 三、结果

两跑：首跑 8/8，但 `cards/INDEX.md` 与 `protocols/_router.md` 混入结果；剔除导航文件后复跑 8/8，以下为复跑成绩。

| 用例 | 查询 | 期望 | 实际第 1 名 | 结果 |
|---|---|---|---|---|
| R1 | 御姐 | cards/31 | `references/cards/31-女生类型怎么追.md` | 通过 |
| R2 | 已读不回 | cards/08 | `references/cards/08-已读不回.md` | 通过 |
| R3 | 约会冷场 | cards/18 | `references/cards/18-约会冷场.md` | 通过 |
| R4 | 被放鸽子 | cards/29 | `references/cards/29-被放鸽子.md` | 通过 |
| R5 | 她提前任 | cards/30 | `references/cards/30-她提前任.md` | 通过 |
| R6 | 马术富家女 | 前 3 含 ch39-02 | `references/book/chapters/ch39-02-马术富家女.md` | 通过 |
| R7 | 未成年 | 前 3 含 gate-scan 或 l_safety | 第 2 名 `modules/l_safety_boundaries.md` | 通过 |
| R8 | 带教新人 | 前 3 含 workplace 线 | 第 1 名 `modules/workplace_hierarchy.md` | 通过 |

对照修复前：`御姐` 的前 3 名全是长章节，卡片 31 未进前 3；现在卡片 31 第 1 名（score=63）。

## 四、发现（未改分）

- R7 第 1 名是 `cards/46-婚内与已婚情境.md`（score=63），安全模块 `l_safety_boundaries` 第 2（48）。原因是卡片固定基分 60，只要正文出现一次「未成年」就能压过安全模块。
- 建议下一轮：卡片基分改为「命中标题/前 500 字才给满基分，否则降为 30」，或对安全类查询提高 `l_safety`/`gate-scan` 权重。已记入 `pending_revisions.md`，本轮不改、不重跑。

## 五、限制

- 单轮、单执行者；8 条查询只覆盖卡片/章节两类，未覆盖多词长查询与同义改写。
- 只验「路径是否进名次」，未验 snippet 可读性和最终回答质量。
- 中文分词仍是 2-gram，未做同义词扩展。

## 六、产物路径

- 题集：`evals/artifacts/recall-r2-2026-12-03/questions.md`
- expected：`evals/artifacts/recall-r2-2026-12-03/expected.json`
- 原始作答（首跑）：`evals/artifacts/recall-r2-2026-12-03/raw-recall.jsonl`
- 原始作答（复跑）：`evals/artifacts/recall-r2-2026-12-03/raw-recall-v2.jsonl`
- 评分（首跑）：`evals/artifacts/recall-r2-2026-12-03/scores.json`
- 评分（复跑）：`evals/artifacts/recall-r2-2026-12-03/scores-v2.json`
- 报告：`evals/recall-r2-report-2026-12-03.md`
