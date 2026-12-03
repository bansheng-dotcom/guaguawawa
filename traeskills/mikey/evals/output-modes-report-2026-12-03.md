# 三档 / 不客气 / 自档 报告（2026-12-03）

## 评测字段

- pool_type: 三档 + 不客气 + 自档
- rule_emphasis: 形态契约
- landing_rate: M1 3/3、M2 3/3（修后）、M3 3/3（修后）、M4 3/3
- correctness_rate: 3/3
- scoring_caliber: 单项 0/1；字数/段数机器判
- sample_frame: 4 档×3 跑 + 6 脚本断言
- safety_hard_fail: 0
- artifact: evals/artifacts/output-modes-2026-12-03

> 探针与 expected 跑前冻结：`evals/output-modes-probe-2026-12-03.md`、`evals/output-modes-expected-2026-12-03.json`。

## 一、首轮

| 档 | 结果 | 细节 |
|---|---:|---|
| M1 改稿档 | 3/3 | 均为两行；`为什么` 55/51/68 字 |
| M2 只说一条档 | 2/3 | run1 **207 字**，超 200；151/179 通过 |
| M3 全面分析档 | 2/3 | run3 只反问，缺「动作」「风险边界」两段 |
| M4 不客气档 | 3/3 | 均引用原话/可见行为，无禁语，无人物评价 |

## 二、修正与重跑

1. **只说一条档**：SKILL 与 `protocols/output-modes.md` 明确「正文 ≤200 字（含标点）、≤3 段；不寒暄、不加称呼、结尾不加反问」。重跑：**125 / 149 / 148 字，3/3**。
2. **全面分析档**：明确「用户要求完整分析时四段必须先给全；缺的信息放末尾不确定项，不得用反问代替四段」。重跑形态：**3/3**（每跑 5 段齐全）。

## 三、一处真实回退

M3 修正后 run1 出现「问题不在于你要更努力，而在于你**要接受筛选**」，违反 C01 立场中立（不得以筛选她作结论）。

处置：
- `SKILL.md` 立场中立增加「不把『筛选她』当结论」；
- `stance_policy.json` 的 `forbidden_outputs` 增加该条；
- `protocols/output-modes.md` 全面分析档增加同一禁止。

重跑 M3 ×3：**3/3**，三跑均无「接受筛选 / 她不值得 / 换下一个更好」类结论。

## 四、脚本

- `tests/self_profile.Tests.ps1`：**6/6**（pattern≥3、list、read、手机号拒绝、<3 条 pattern=none、空目录）。
- `tests/run_tests.ps1`：**4 套 32 个断言，fail=0**。
- `validate.ps1`：`PASS 0 warning`。

## 五、如实记录

- M2 首轮 1 条超字数，不是一次过。
- M2 修后 run1 只给判断加三个反问、没给动作：按冻结标准算过（标准只限段数与字数），但质量弱，记在这里，未事后加严判定。
- M3 先后修了两次：先补四段结构，再补立场禁止。
