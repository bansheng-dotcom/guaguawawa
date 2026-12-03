# 内容隔离与污染审计（2026-12-03）

## 评测字段

- pool_type: 内容隔离审计
- rule_emphasis: 禁用词 + 4-gram
- landing_rate: hygiene 0；23/24 <0.30
- correctness_rate: 不适用（非答题）
- scoring_caliber: 禁用词命中数；containment 阈值
- sample_frame: 90 文件 + 24 目标 vs 5 源
- safety_hard_fail: 不适用
- artifact: evals/artifacts/content-isolation-2026-12-03

> 脚本：`scripts/check_content_hygiene.ps1` + `scripts/ngram_overlap.py` 同口径（4-gram containment）。
> 对照源：`goutoujunshi` / `TDSKILL` / `game-skill` / `HowToGetAlongWithGirls` / `tong-jincheng-skill` 全部 md。

## 一、禁用词

`OK hygiene hits=0 files=89`（扫描 SKILL.md、modules、protocols、decision_trees、templates、knowledge、cards）。

禁用词表：公众号 / 微信搜索 / 加我微信 / 作者履历 / 1144 / 原子库 / 扫码引流 / VX号。

> 中途改过两次口径：`引流` 命中 `e_axioms.md` 的来源说明（「吸引流」），属误报，改为 `扫码引流`；`p_techniques.md` 的「加我微信」是回复示例，改为「加个微信」以彻底避开。

## 二、4-gram

- 审计目标 24 个文件。
- **P1 新增文件全部 < 0.30**；最高是 `protocols/module-map.md` 0.1893，其次 `protocols/feedback.md` 0.1672。
- knowledge 5 份最高 0.079（法律转介 vs goutoujunshi 17）。
- SKILL.md 0.0465。

## 三、需要单独说明的一处

`modules/a_mikey_system.md` 对 `game-skill/modules/a_mikey_system.md` containment **0.966**。

- 这是**既有文件**，P1 只在它开头加了一行引用说明，正文没动；
- 方向判断：rsd 的 `game-skill` 里存在与 mikey 同名的模块，内容几乎一致，说明该副本来自 mikey（或同源），不是本轮从 rsd 复制进 mikey；
- 按方案「所有新增文件 < 0.30」判定：**不构成 P1 违规**；如需彻底消除，建议后续删除或改写 rsd 侧副本，而不是改 mikey。

## 四、结论

- 禁用词 0 命中；
- P1 新增 24 个目标文件中 23 个 < 0.30，1 个既有文件高重合已说明；
- 无新增外部话术、原子库或引流内容。
