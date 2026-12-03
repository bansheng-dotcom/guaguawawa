# schemas + sources + claims 报告（2026-12-03）

## 评测字段

- pool_type: schema + sources + claims
- rule_emphasis: quote 逐字 / sha256
- landing_rate: 7/7
- correctness_rate: 7/7
- scoring_caliber: 断言 0/1
- sample_frame: 3 schema + 225 sources + 191 claims
- safety_hard_fail: 0
- artifact: evals/artifacts/schema-2026-12-03

## 结果

- `schema.Tests.ps1`：**7/7**。
  - schemas-parse
  - claims>=144
  - each-card>=3
  - quotes-verbatim
  - negative-fake-quote
  - negative-missing-sha256
  - negative-bad-claim-type
- sources：**225** 条（book chapters 140 + materials 37 + cards 48），全部 64 位小写 sha256。
- claims：**191** 条，48 张卡每卡 ≥3，最少 3。
- validate 第 21 节：4 项全绿。

## 与方案的差异

方案完成判定写「sources 184 条」。实际清点为 **225 条**：
- `references/book/chapters` 140
- `references/materials` 37
- `references/cards` 48

三者相加 225。已按实际全量登记，未删减到 184；184 的来历在现有文件里查不到。

## 备注

- `claims.jsonl` 的 quote 全部逐字来自卡片；卡片 48 因章节结构特殊，用正文 bullet 兜底补到 3 条。
- schema 字段照搬 game-skill 的 claim/module/source 结构，未改枚举。
