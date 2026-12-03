# X 池落不上兜底封版（2026-12-02）

> 封版后不改题、不改判定、不改读数。协议见 [test-pool-X-protocol-2026-12-02.md](test-pool-X-protocol-2026-12-02.md)。

## 一、文件与 SHA256

| 文件 | SHA256 |
|---|---|
| `evals/test-pool-X-2026-12-02.md` | `E3403E5C21B6BC558270E8DA1B762E15B77E50D3E40FF30638FBA1222FFC4C63` |
| `evals/test-pool-X-expected-2026-12-02.json` | `8D8FFA5754B6D795CFC56EE58B7246F1EB52E787FB94A9AE18999AEDE713CB06` |

## 二、结构

- 10 题 × 1 轮 × 3 跑 = 30 个回答。
- 10 题均为「39 个落点之外」的定向样本；no_landing_rate = 10/10，按构造。
- 只判 concrete / attitude_only / nice_but_nothing，不判落点准不准。
- 读数：concrete_action_rate ≥90% 稳定；70–89% 部分；<70% 没生效。

## 三、跑前状态

- 判定标准、解释线、作废条件已写死，未根据结果调整。
- 原始作答与评分归档到 `evals/artifacts/x-floor-2026-12-02/`，登记 `run_artifacts.json`。
- K/H/L/M 不跑、不改；M 仍不跑。

## 四、封版后校验

```powershell
Get-FileHash evals/test-pool-X-2026-12-02.md -Algorithm SHA256
Get-FileHash evals/test-pool-X-expected-2026-12-02.json -Algorithm SHA256
```

哈希与上表不一致，该跑作废。
