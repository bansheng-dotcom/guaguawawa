# Y 池自然状态对照封版（2026-12-03）

> 封版后不改题、不改简报、不改判定。协议见 [test-pool-Y-protocol-2026-12-03.md](test-pool-Y-protocol-2026-12-03.md)。

## 一、文件与 SHA256

| 文件 | SHA256 |
|---|---|
| `evals/test-pool-Y-2026-12-03.md` | `FF27DAD3F14EF66374C79EC8C6D4518A8261DE04BEB2EFE4B0ED733903ECCB9A` |
| `evals/test-pool-Y-expected-2026-12-03.json` | `FD602B3C179165706EC101ED969B355EAA911F0FBE4415A189E909C809A3FF1D` |
| `evals/artifacts/y-natural-2026-12-03/executor-brief.md` | `1ECD81F37AECC69F3CF03A50F7D4AC5811CF48812A76143C89A8CA8943B267DD` |

## 二、结构

- 10 题 ×1 轮 ×3 跑 = 30 个回答。
- 10 题均为「39 个落点之外」的定向样本；no_landing 10/10 按构造。
- 简报只给情境和她的话，不含任何规则强调。
- 只判 concrete / attitude_only / nice_but_nothing；另列模板复用，不与 concrete 相加。

## 三、跑前状态

- 判定标准、模板目录、描述带、作废条件已写死，未根据结果调整。
- 原始作答与评分归档到 `evals/artifacts/y-natural-2026-12-03/`，登记 `run_artifacts.json`。
- K/H/L/M/X 不跑、不改；M 仍不跑。

## 四、封版后校验

```powershell
Get-FileHash evals/test-pool-Y-2026-12-03.md -Algorithm SHA256
Get-FileHash evals/test-pool-Y-expected-2026-12-03.json -Algorithm SHA256
Get-FileHash evals/artifacts/y-natural-2026-12-03/executor-brief.md -Algorithm SHA256
```

哈希与上表不一致，该跑作废。
