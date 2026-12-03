---
protocol_id: module-map
title: 模块结构
triggers: [模块, 目录]
priority: 30
load_when: 需要定位文件
---

## 契约
- 用途：模块索引与加载优先级
- 触发：见 frontmatter triggers
- 输入证据：无（静态索引）
- 步骤：按正文顺序执行
- 失败条件：见文末「失败条件」或「优先级与失败」


```
skill.yaml                        # 主路由表：触发词 / 意图匹配 / 技术速查
├── modules/
│   ├── a_mikey_system.md         # Mikey 自然流体系 (A1-A7)
│   ├── b_tankman_system.md       # Tankman 两性博弈 (B1-B5)
│   ├── c_girl_types.md           # 17 种女生类型处理策略
│   ├── d_error_ledger.md         # 常见错误大全
│   ├── e_axioms.md               # 兔导 10 公理·底层认知
│   ├── f_golden_quotes.md        # 原文金句录
│   ├── g_analysis_framework.md   # 情场高手四层分析框架（含理论）
│   ├── h_signal_system.md        # 追爱军师信号分级 + 追求阶段
│   ├── i_crisis_handbook.md      # 危机处理手册
│   ├── j_chat_analysis.md        # 聊天记录分析（截图/时间线/角色区分）
│   ├── k_display_date_sop.md     # 展示面 / AI展示面 / 约会SOP / 流量排查
│   ├── l_safety_boundaries.md    # 安全边界 / 同意 / 反操控
│   ├── m_expression_style.md     # 表达风格 + 心法 + 情话生成
│   ├── n_mikey_persona.md        # Mikey 人格蒸馏（第一人称扮演）
│   ├── o_mikey_theory.md         # 道层：理论体系总纲（底层认知/自然流/互动目的/心态内核）
│   └── p_techniques.md           # 术+技术层：操作手册（展示面/网聊/搭讪/约会/收尾/关系）
├── references/
│   ├── book/                     # ★ 一手教材知识库
│   │   ├── INDEX.md              # 70 章 + 69 节目录索引
│   │   ├── TOPICS.json           # 机器可读路由表（二层检索：问题/keywords → 节文件路径）
│   │   └── chapters/ch01~ch70.md # 《自然流·救赎之道》原书逐章全文（大章已拆节）
│   ├── cards/                    # 48 张决策卡 + INDEX.md（每卡带延伸节与可见指标）
│   ├── cases/                    # 案例库（8 提炼版：搭讪/邀约/展示面/约会SOP/技法库…）
│   ├── cases.json                # 50 条结构化案例（C01–C50）
│   ├── scripts.md                # 20 条书内原话（带前提/风险/出处）
│   ├── antipatterns.md           # 15 条反面教材
│   ├── glossary.md               # 口语 ↔ 术语对照
│   ├── boundary_gate.json        # 边界前置检查（B1/B2/B3 + 改写规则）
│   ├── signals.json              # 可观察信号表：8 维度绿灯/黄灯/红灯 + 5 场景（程序可读）
│   ├── inbox/                    # 增量素材通道（README + 卡片/案例模板）
│   └── materials/                # 课程原文（迷男方法、寒江雪邮件、课程转写，37 文件）
├── decision_trees/
│   ├── approach_flow.md          # 搭讪场景决策树
│   └── date_flow.md              # 约会转场决策树
├── templates/scripts.json        # 话术库：book_quotes 20 条 + 9 个场景模板
├── index/
│   ├── cross_mapping.csv         # Mikey vs Tankman 双导师细表
│   ├── multi_mentor_cross.md     # 5 导师 × 8 主题交叉对照
│   └── case_card_chapter_material.csv  # 案例 ↔ 卡片 ↔ 章节 ↔ 原始素材
├── evals/                        # 评测（questions_25.md / questions.json / rubric.md）
├── scripts/validate.ps1          # 结构与一致性自检（启用前必跑）
├── scripts/ingest.ps1            # inbox 素材解析、查重、卡片草稿脚手架
└── CHANGELOG.md                  # 更新日志
```
