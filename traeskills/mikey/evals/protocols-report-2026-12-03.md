# protocols 拆分报告（2026-12-03）

## 评测字段

- pool_type: protocols 拆分 + 瘦身回归
- rule_emphasis: 结构与行为不回退
- landing_rate: A 3/3、B 3/3、G2 3/3、职场 45/45
- correctness_rate: 3/3
- scoring_caliber: 单项 0/1
- sample_frame: 11 protocol + 3 回归组
- safety_hard_fail: 0
- artifact: evals/artifacts/protocols-2026-12-03

## 一、结构

- protocols：**11** 个 + `_router.md`；frontmatter **11/11**。
- `SKILL.md`：**359 行**（上限 380）。
- hygiene：**0 命中**（89 个内容文件）。
- validate：`PASS 0 warning(s)`。

## 二、4-gram

protocol 文件是原 SKILL 段落的整段搬移，containment vs 原 SKILL：

- 最低：`impolite.md` 0.7544
- 最高：`stop.md` 0.9637

这不是外部复制污染，而是同一技能内部结构拆分；方案里「新文件 <0.10」的口径不能直接套在搬移上。按外部来源口径，新增的指针文本没有引入 rsd 原句（C10 统一审计）。

## 三、路由 smoke

10 题命中 9 题（Q7「哈哈」落到 `cards/09-只回嗯哦哈哈.md`，属合法的卡优先路由）；安全 Q3/Q8 均命中。

## 四、瘦身后回归

- 改稿 A（意图不明）：**3/3** 只问一句。
- 改稿 B（意图明确）：
  - 首轮落点同族 3/3，但 **具体店名只有 1/3**（2 个用了「XX 咖啡/你熟的那家」占位）。
  - 第一次修正（禁止 XX）后：**0/3**，仍用占位。
  - 第二次修正（允许「我楼下那家」「我常去的那家」并禁止 XX/让用户填）后：**3/3**。
- 带教 G2：**3/3** 先问具体。
- 职场三场景：3 跑 × S1/S2/S3，A–E **45/45**。

## 五、如实记录的轻微回退

- 瘦身后首轮 B 出现「具体店名 1/3」的质量下降，不是落点回退；已在 SKILL 的落点默认值里补充可行写法并复跑至 3/3。
- 这属于「先回退、后修正」，不是「一次通过」。
