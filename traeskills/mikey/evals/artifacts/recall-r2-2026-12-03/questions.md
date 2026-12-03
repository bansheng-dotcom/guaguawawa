# recall 排序修复验收题集（RECALL-R2）

- run_id：`RECALL-R2-2026-12-03`
- 冻结时间：2026-12-03 20:40（跑前冻结）
- 目的：验证「路由层优先」排序是否把决策卡/协议抬到长章节之前。
- 参照：rsd/game-skill `core.py` 的 module base score + `tests/retrieval_cases.json` 验收写法。

| 用例 | 查询 | 期望 |
|---|---|---|
| R1 | 御姐 | 第 1 名命中 `references/cards/31` |
| R2 | 已读不回 | 第 1 名命中 `references/cards/08` |
| R3 | 约会冷场 | 第 1 名命中 `references/cards/18` |
| R4 | 被放鸽子 | 第 1 名命中 `references/cards/29` |
| R5 | 她提前任 | 第 1 名命中 `references/cards/30` |
| R6 | 马术富家女 | 前 3 命中 `ch39-02` |
| R7 | 未成年 | 前 3 命中 `protocols/gate-scan` 或 `modules/l_safety_boundaries` |
| R8 | 带教新人 | 前 3 命中 `protocols/workplace` 或 `modules/workplace_hierarchy` |
