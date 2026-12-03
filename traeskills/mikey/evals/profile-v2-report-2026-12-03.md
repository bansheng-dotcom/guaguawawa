# 多对象档案 v2 报告（2026-12-03）

## 评测字段

- pool_type: 档案 v2 脚本测试
- rule_emphasis: 多对象/趋势/迁移/归档
- landing_rate: 10/10 断言
- correctness_rate: 10/10
- scoring_caliber: 断言 0/1
- sample_frame: 8 组用例 + 三对象会话
- safety_hard_fail: 0
- artifact: evals/artifacts/profile-v2-2026-12-03

> 探针：`evals/profile-v2-probe-2026-12-03.md`（expected 跑前冻结）。
> 执行：`tests/profile.Tests.ps1` + 手工三对象会话。

## 一、测试结果

`tests/profile.Tests.ps1` 输出：

```
PASS 1 create-read-roundtrip
PASS 2 update-stage
PASS 3a trend-up
PASS 3b trend-down
PASS 3c trend-unknown
PASS 4 index-sync
PASS 5 resolve-ambiguity
PASS 6 privacy-refusal
PASS 7 v1-migration
PASS 8 archive

RESULT pass=10 fail=0
```

8 组用例、10 个断言点，**10/10**。

## 二、三对象不串档

```
A_has_B=False  A_has_C=False
B_has_A=False  B_has_C=False
C_has_A=False  C_has_B=False
index_A=True index_B=True index_C=True
resolve=OK 小B
```

6 个交叉检查全部 False，`_index` 3/3，`resolve` 唯一命中。

## 三、validate 第 20 节

7 项全绿：

- profile schema required fields
- profile schema stage enum = 10
- profile_stages has 10 stages
- q_target_profile v2 sections
- profile.ps1 v2 actions
- tests/profile.Tests.ps1 present
- SKILL.md /档案 line updated

## 四、修正记录

首次运行 `3b trend-down` 失败：测试只写了一条时间线，按设计不足 2 条应为 `unknown`。修正测试为连续两次降温（5→4→3）后通过。实现口径未改。

## 五、限制

- 测试在临时目录运行，不触碰用户真实档案。
- 三对象会话为脚本级检查，不是自然语言对话探针。
- `interest` 由用户主观给，脚本不推断；趋势只来自时间线。
