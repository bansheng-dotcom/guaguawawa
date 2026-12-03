# 模块 catalog 报告（2026-12-03）

## 评测字段

- pool_type: 模块 catalog 生成
- rule_emphasis: frontmatter 完整性
- landing_rate: 19/19
- correctness_rate: 19/19
- scoring_caliber: 断言 0/1 + 负向退出码
- sample_frame: 19 模块 + 1 负向
- safety_hard_fail: 0
- artifact: evals/artifacts/catalog-2026-12-03

## 结果

- 正向：`build_catalog.ps1 -Check` 退出 0，`modules=19`；生成 `index/module_catalog.json` 19 条。
- 一一对应：catalog 19 条 vs 模块文件 19 个。
- `module_id` 唯一，所有路径可解析。
- 负向：复制两份模块并制造重复 `module_id`，`-Check` 输出 `FAIL duplicate module_id: mikey-system`，退出码 1。
- validate 第 11 节 4 项全绿。

## 备注

- `skill.yaml` 的手写 intents 原文保留，未覆盖；catalog 是生成源，skill.yaml 继续作为兜底。
- 19 个模块均新增 frontmatter，未改动正文。
