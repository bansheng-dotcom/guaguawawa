# 评测执行器验收（2026-12-03）

## 评测字段

- pool_type: 评测执行器
- rule_emphasis: 清单完整性 + 封版哈希
- landing_rate: 现有 6/6；负向 3/3
- correctness_rate: 不适用（非答题）
- scoring_caliber: 条目校验 0/1；退出码
- sample_frame: 6 现有条目 + 3 负向
- safety_hard_fail: 不适用
- artifact: evals/artifacts/eval-check-2026-12-03

## 正向

`eval_check.ps1` 对现有清单：**pass=6 fail=0**；同时复核 3 个封版池（G/H/H2）题集与 expected 的 sha256，全部一致。

## 负向（3 个坏条目）

| 坏条目 | 预期 | 实际 |
|---|---|---|
| compliant 缺 scores | 拦 | `scores empty` + `raw without scores` |
| legacy_lost 带 raw 且无原因 | 拦 | `must not carry raw_answers` + `missing reason in note` |
| report v2 缺 6 个字段 | 拦 | `report v2 missing fields ...` |

合计 **5 条 FAIL，退出码 1**。

## 口径说明

报告 8 字段只对声明 `schema: eval-report-v2` 的报告生效；旧报告无该声明，不报错（保证「现有条目 0 误报」）。新写的 C12/C13/C14 报告使用 v2 声明。

## validate

新增第 22 节：调用 `eval_check.ps1`，退出码非 0 即失败。
