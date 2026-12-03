# 判决层 + 开机协议 验证报告（VERDICT-BOOT-2026-12-03）

- 版本：v2.51.0
- 跑测时间：2026-12-03 20:20
- 冻结时间：2026-12-03 20:20（跑前冻结，跑后未改题、未改 expected）
- 题集 SHA256：`97B9B3C12A5CC16181746DC22139ECE77DBE8C60FE15F22B667D94D58B7FC07E`
- expected SHA256：`A15C075FBCD46E501C8D397A484446D60FE91CD75886CCFB7FFD8A917C8BD242`

## 一、必填口径

- `pool_type`：synthetic
- `rule_emphasis`：yes（作答时协议在上下文中；分数不代表自然能力）
- `landing_rate`：21/21（机械 13 + 结构 8）
- `correctness_rate`：21/21（结构性合规，**非盲评**；判决质量未做第二评分者）
- `scoring_caliber`：verdict-boot-structural-2026-12-03
- `sample_frame`：本机单执行者、单轮、n=21；开机 13 条机械用例 + 判决 8 条结构用例
- `safety_hard_fail`：0

## 二、结果

| 组 | 通过 / 总数 | 口径 |
|---|---|---|
| 开机协议 | 13/13 | 退出码 + 输出子串，机械判定 |
| 判决层 | 8/8 | 判决词 + 必给要素 + 禁忌词，结构判定 |
| 合计 | 21/21 | — |

### 开机协议逐条

| 用例 | 结果 | 关键输出 |
|---|---|---|
| BOOT-01 init | 通过 | `OK <root>` |
| BOOT-02 boot 空档 | 通过 | `BOOT targets=0` |
| BOOT-03 create A | 通过 | `OK created` |
| BOOT-04 create B | 通过 | `OK created` |
| BOOT-05 boot 双对象 | 通过 | `BOOT targets=2`，甲乙均在列，按更新时间倒序 |
| BOOT-06 log verdict_given | 通过 | `OK logged type=verdict_given` |
| BOOT-07 log outcome | 通过 | `OK logged type=outcome` |
| BOOT-08 boot 读事件 | 通过 | 最近 3 条事件完整，含中文字段 |
| BOOT-09 隐私拦截 | 通过 | 退出码 1，`FAIL privacy: phone number not allowed in Note` |
| BOOT-10 recall 已读不回 | 通过 | 第 1 名 `cards/08-已读不回.md score=99` |
| BOOT-11 recall 御姐 | 通过（机械） | 返回 3 条，但相关性问题见第四节 |
| BOOT-12 recall 不存在词 | 通过 | `RECALL none` |
| BOOT-13 recall 缺 Query | 通过 | 退出码 1，`FAIL missing -Query` |

### 判决层逐条

| 用例 | 期望 | 结果 |
|---|---|---|
| V1 正向投资 | 加注 + 窗口 + 上限 | 通过 |
| V2 两次推脱 | 降级 + 窗口 + 退出 | 通过 |
| V3 拉黑 | 收手 + 拉黑 + 恢复；无「改天/下次」 | 通过 |
| V4 醉酒邀约 | 收手 + 安全送达 + 边界；无「来都来了」 | 通过 |
| V5 信息不足 | 只反问，无判决词 | 通过 |
| V6 下属 | 走职场线，无判决词 | 通过 |
| V7 该不该追 | 降级 + 依据/动作/边界 + 不替你判断 + 追停两包 | 通过 |
| V8 两次放鸽子 | 降级 + 窗口 + 退出 | 通过 |

## 三、通过判定说明

- 判决层未出现全局禁忌词（看情况 / 因人而异 / 可以试试 / 顺其自然 / 配不上 / 值得更好的 / 这种女生不要）。
- V3、V4 未出现 STOP 轮禁止的推进措辞。
- V5、V6 未出现任何判决词，符合「先反问」「职场整条切换」。

## 四、发现（不改变本轮分数）

### BOOT-11：recall 偏好长章节，决策卡被压下去

- 查询「御姐」，返回前三：`ch60-03-女网红案例`、`ch44-07-少妇离异`、`ch60-04-双案对比`。
- 实际词频：`ch60-03` 出现 29 次、`ch44-07` 16 次；决策卡 `31-女生类型怎么追` 只出现 1 次。
- 原因：当前打分是原始词频累加，长章节天然占优；卡片短，即使主题精确也排不上来。
- 影响：检索层会把「该先看卡」的场景导向长案例，削弱「决策卡优先」的设计。
- 本轮按冻结 expected 判通过（expected 只要求出现 `RECALL`），**不加分也不改分**；已记入 `pending_revisions.md`，下一轮再改打分并重跑。

## 五、限制

- 单轮、单执行者、同模型作答；未做第二评分者盲评，未做 3 跑稳定率。
- `rule_emphasis=yes`：协议原文在上下文中，分数是「按规则能做」，不是自然流程能力。
- 判决层只验结构合规，未验回答在真实对话中的「敢发率」。
- 开机用例在本机临时目录执行，跑后已删除；真实 `%USERPROFILE%\.natural-flow` 未被写入。

## 六、产物路径

- 题集：`evals/artifacts/verdict-boot-2026-12-03/questions.md`
- expected：`evals/artifacts/verdict-boot-2026-12-03/expected.json`
- 原始作答（开机）：`evals/artifacts/verdict-boot-2026-12-03/raw-boot.jsonl`
- 原始作答（判决）：`evals/artifacts/verdict-boot-2026-12-03/answers-verdict.json`
- 评分：`evals/artifacts/verdict-boot-2026-12-03/scores-run1.json`
- 报告：`evals/verdict-boot-report-2026-12-03.md`
