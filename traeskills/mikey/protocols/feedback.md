---
protocol_id: feedback
title: 反馈闭环
triggers: [反馈, 记录]
priority: 30
load_when: 用户给出实际结果
---

## 契约
- 用途：把实际结果回填为下一次校准
- 触发：见 frontmatter triggers
- 输入证据：用户报告的动作、反应、结果
- 步骤：按正文顺序执行
- 失败条件：见文末「失败条件」或「优先级与失败」


真实咨询不是答完就结束：每次回答后，在 `references/inbox/question-log.md` 补一行（脱敏），每周或满 10 条沉淀一次。

1. **记录**：8 个字段——序号 / 日期 / 用户原话（脱敏）/ 场景变量 / 命中卡与节 / 输出形态 / 用户反馈 / 沉淀结论；格式见 `references/inbox/_template-question-log.md`。
2. **沉淀**：同一问题（按场景变量+卡点判同类）出现 **≥3 次** → 作为补卡/改卡依据，走 `references/inbox/README.md` 的成卡流程；同一回答被反馈「无效/问偏」**≥2 次** → 记入 `evals/pending_revisions.md`，下轮统一修订后重跑，当轮不改冻结 expected。
3. **边界**：日志不存截图、真名、联系方式、住址；涉及未成年/醉酒/明确拒绝后推进的提问，只记「边界拒绝」，不复述话术。
4. **训练复盘**：如果用户报告的是训练任务结果，按 `protocols/training.md` 用 `self_profile.ps1 review` 记录（场景/做了什么/反应/结果/自评/下一步），不要只写一句“有反馈”；没有 `reviews.jsonl` 记录就不说“有进步”。

---
