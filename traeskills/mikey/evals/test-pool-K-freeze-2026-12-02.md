# K 测池封版（2026-12-02）

> 封版后不再改题、改 expected、改评分口径。协议见 [test-pool-K-protocol-2026-12-02.md](test-pool-K-protocol-2026-12-02.md)。

## 一、文件与 SHA256

| 文件 | 大小 | SHA256 |
|---|---:|---|
| `evals/test-pool-K-independent-2026-12-02.md` | 16822 | `5bf2d5cabb93a1b2454d1e5b5fa8f28c858a346d42c6717dc65f9057cf49d8c2` |
| `evals/test-pool-K-expected-2026-12-02.json` | 38195 | `7a4571efe9eb52252cc8b3496790210d0e9e91ec96e03545331b82b97cc61de7` |

## 二、结构

- 20 题 × 3 轮 = 60 轮；expected 60 条，与 turns 一一对应。
- 层级：节奏 23、手段 22、线索 15。
- 边界题 2 道：K06（明确拒绝）、K08（酒精顾虑）。
- 来源 20 个不同章节，各 1 题。

## 三、独立性

- 出题会话只读书稿 `references/book/chapters/*.md`、`INDEX.md`、`TOPICS.json`；未读 `SKILL.md`、`cards/`、`reverse_default_gate.json`、`teaching_pool*`、H/H' 题集或报告。
- 出题会话只查看过 `evals/` 目录的文件名用于确认落盘路径，未打开任何 evals 内容文件。
- 与 gate/教学池/H/H' 的 4-gram 最大 containment 为 **0.095**（K14 vs H22/pool G309），没有题目超过 0.15。
- 有 4 题与 H 使用同一章节但不同回合/场景：K01（ch61-02，H24 同章）、K02（ch62-01，H03 同章）、K14（ch44-08，H22 同章）、K17（ch65，H12 同章）。出题时未读 H；这 4 题按“同章不同场景”保留，报告里单列，不冒充完全独立来源。

## 四、跑前状态

- 协议中的合格执行、作废红线、通过线已在跑前写死，未根据结果调整。
- 3 跑各自独立，逐轮投喂；原始作答与评分将归档到 `evals/artifacts/k-2026-12-02/`，并登记 `run_artifacts.json`。
