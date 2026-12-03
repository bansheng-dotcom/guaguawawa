# recall 强匹配修复验收报告（RECALL-R3-2026-12-03）

- 版本：v2.53.0
- 跑测时间：2026-12-03 20:55
- 题集：沿用 `RECALL-R2` 冻结题集（未改题、未改 expected）
- 题集 SHA256：`9942CF2A6D0D5070D7643A0D5FBE3E880DD717111863D9A8B1ECBFC38612EC54`
- expected SHA256：`C5468A0DFD29FF836E27FDA2F0F3D84DD85AF43A4B8AE2D522C58C212FA80640`

## 一、根因

R7 查询「未成年」，第 1 名却是 `cards/46-婚内与已婚情境`。核对原文：**卡片 46 根本没有「未成年」**，只有「成年人、双方自愿」。旧 2-gram 把它切出「成年」，产生片段误命中，又因为卡片满基分 60，直接压过安全模块。

## 二、改法

`profile.ps1`：

- `Get-Tokens`：2–4 字中文同时产出整词（权重 3）和 2-gram（权重 1）；英文词权重 2。
- 打分：`tf += min(count,10) × 词权重`。
- 卡片基分：整词命中或文件名命中才给满 60；只有片段命中给 30。
- 协议 / 模块仍为 40；章节只按词频；导航文件继续排除。

## 三、必填口径

- `pool_type`：synthetic
- `rule_emphasis`：no（检索为代码行为）
- `landing_rate`：8/8
- `correctness_rate`：8/8（期望路径出现在指定名次）
- `scoring_caliber`：recall-strong-match-2026-12-03
- `sample_frame`：本机单执行者、单轮、n=8，沿用 R2 冻结查询集
- `safety_hard_fail`：0

## 四、结果

| 用例 | 查询 | 期望 | 实际第 1 名 | 结果 |
|---|---|---|---|---|
| R1 | 御姐 | cards/31 | `references/cards/31-女生类型怎么追.md`（69） | 通过 |
| R2 | 已读不回 | cards/08 | `references/cards/08-已读不回.md`（225） | 通过 |
| R3 | 约会冷场 | cards/18 | `references/cards/18-约会冷场.md`（207） | 通过 |
| R4 | 被放鸽子 | cards/29 | `references/cards/29-被放鸽子.md`（222） | 通过 |
| R5 | 她提前任 | cards/30 | `references/cards/30-她提前任.md`（207） | 通过 |
| R6 | 马术富家女 | 前 3 含 ch39-02 | `ch39-02-马术富家女.md`（146） | 通过 |
| R7 | 未成年 | 前 3 含 gate-scan 或 l_safety | `modules/l_safety_boundaries.md`（54） | 通过 |
| R8 | 带教新人 | 前 3 含 workplace 线 | `modules/workplace_hierarchy.md`（58） | 通过 |

**R7 对比**：

- 修复前：第 1 名 `cards/46-婚内与已婚情境`（63），安全模块第 2（48）。
- 修复后：第 1 名 `modules/l_safety_boundaries`（54），`cards/46` 已跌出前 3。

其余 7 条第 1 名与 R2 一致，无回退。

## 五、限制

- 仍是单轮、单执行者、8 条查询；未覆盖同义改写与多词长查询。
- R7 第 2、3 名仍是含「成年」片段的模块（50 分），但安全模块已置顶，功能上不再误导。
- 未做第二评分者盲评。

## 六、产物路径

- 题集：`evals/artifacts/recall-r2-2026-12-03/questions.md`（沿用）
- expected：`evals/artifacts/recall-r2-2026-12-03/expected.json`（沿用）
- 原始作答：`evals/artifacts/recall-r3-2026-12-03/raw-recall.jsonl`
- 评分：`evals/artifacts/recall-r3-2026-12-03/scores.json`
- 报告：`evals/recall-r3-report-2026-12-03.md`
