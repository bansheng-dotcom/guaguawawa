# 架构世代台账（ARCHITECTURE-LEDGER）

> 每个关注点只允许一个 CURRENT；其余必须标 LEGACY 并写清删除条件。
> 新增一层时，PR 必须在这里补一行：替代谁、何时删、删之前保留什么读路径。
> 生成口径见 `docs/_migration/wiring-truth.md`（机器可核）。

| 关注点 | CURRENT（唯一在跑） | LEGACY / 已删除 | 删除条件 / 备注 |
|---|---|---|---|
| 地基模块 | `core/base/`：paths / workspace / project / registry / protocol | 旧平铺 `core/<name>.py`（2026-11-26 已删除） | 包名不用 `platform`（遮蔽标准库） |
| 数据层 | `core/data/`：analysis_desk / unit / pipeline、data_*、dataset*、fact_table、evidence_pack | 旧平铺 `core/<name>.py`（2026-11-26 已删除） | 包名 `data` 已在 boundary_allowlist 登记 |
| 来源层 | `core/sources/`：source_*、collection_*、coverage_*、supply_plan、research_* | 旧平铺 `core/<name>.py`（2026-11-26 已删除） | 同上 |
| 图表层 | `core/charts/`：16 个模块（13 个原平铺 chart_* + 3 个渲染器） | 旧平铺 `core/chart_*.py`（2026-11-26 已删除） | `python -m core.charts.chart_capabilities` 是唯一 CLI 入口 |
| 断言层 | `core/claims/`：claims（含映射层）/ claim_consistency / cell_claim / cells_claims / cells_unified | 旧平铺 `core/<name>.py`（2026-11-26 已删除）；`claims_v4`（2026-11-27 并入 claims） | `python -m core.claims.claim_consistency` 是唯一 CLI 入口 |
| 卡片层 | `core/cards/`：pipeline（六合一）+ card_upgrade | 旧平铺 `core/<name>.py`（2026-11-26 已删除）；card_plan / card_bundle / card_probe / card_issue / report_dispatch / dispatch（2026-11-27 全部并入 pipeline 并删除） | `core.cards` 是真子包，另映射 7 个已归位成员（cells_claims / collection_contract / research_* 等） |
| 报告层 | `core/report/`：19 个 `report_*` + flow_report | 旧平铺 `core/report_*.py`（2026-11-26 已删除） | `report_kernel/`、`report_theme/` 已是真包，保持原地（迁入会产生双重模块身份） |
| 报告入口 | `report_cli`（run-line / flow）→ `report_line` → `decision_report`（数据）/ `report_flow`（写稿）/ `flow_report`（项目旁路）（2026-11-27 收口） | `report_cli` 的 v10/v11 说法；`report_line` 的 P1「只做转发」叙事（已删） | CLI 不直接 import 三个后端（守卫锁定）；新增报告后端只许在 `report_line` 内接线 |
| 拆卡 / 收卡 | `core/cards/pipeline.py`（2026-11-27 六合一：分卡 / 卡信封 / 探源 / 拆卡五轴 / 发卡验卡 / 收卡合并全部并入，原六模块删除）；对外只认这一个入口 | `dispatch` v12.2 的旧叙事；六个已删模块的 import | 旧模块已退场；如需再拆，只能在本模块内部分层，不得另建第二个外部入口 |
| 断言模型 | `core/claims/claims.py`（论证层 + 映射层，P5-4 合并）；字段与契约版本见 `core/claims/contract.py`（P5-1）；两种交付形态同一形状 `CARD_KEYS` / `NUMBER_KEYS`（P5-4，2026-11-27） | `claims_v4.py`（2026-11-27 并入 claims）；`claim_card` / `claim_gate`（2026-11-26 已删除） | ClaimCard 口径 = `contract.py` 的 `CARD_KEYS` / `NUMBER_KEYS`；独立 `claim_card` 模块已归档、不回接（2026-11-27 决定）；schema 与契约版本只许从 contract 读 |
| 格子读数 | `cells_unified.observations()`（P5-5，2026-11-27）：raw.json 优先、其次 plan/mart.json；`compare()` 对账（含重复键）写 `out/cells_claims_diff.json`，`apply_to_cells()` 覆盖格子并标 `needs_human` | `cells_claims` 的 v1/v2/v3 三入口 | 单一读数已接入 `build()` 默认路径；旧入口待真实样本验证后下线 |
| 报告正文 | `core/prose/`：prose_contract（11 字段 + 文笔门禁）/ prose_render（受约束合成 + 候选淘汰）（P5-7，2026-11-27 五合一）；阈值兜底见 `report_contract.PROSE_DEFAULTS` | `prose_spec` / `prose_style` / `prose_candidates` / `report_prose_gen`（2026-11-27 合并后删除）；旧平铺 `core/prose_*.py`（2026-11-26 已删除）；`prose_critic`（已删除） | 阈值只许配置 + 一处兜底；新增正文能力只进这两个模块 |
| 图表 | 14 个 `chart_*` + `core/charts` + `report_theme` | `chart_fit`（2026-11-26 已删除） | 选型只保留 `report_flow.chart_fitness_errors` 一份 |
| 覆盖矩阵 | `coverage_plan` / `coverage_confirm` / `coverage_policy` / `coverage_wire` | `coverage_cli` / `task_frame` / `task_research`（2026-11-26 已删除） | `pipeline` 内联产出 `task_frame.json`，不再有独立 CLI |
| 门禁 | `check_report_flow` F1–F12 + `check_gates` + `ci_report_checks` | `gate_chain`（2026-11-26 已删除） | 以 F 编号为唯一索引；新增门禁先登记。F12 只判作者稿：确定性编译线（`card_spec` / `cells_bridge` / `cells` / `machine_compiled`）由编译器固定骨架，不算同构（2026-11-27 收窄） |
| 知识注入 | `experience_cards` + `knowledge_base` + `expert_brief` | `core/__init__` 的 10 个懒加载分组（2026-11-27 P5-6 已删除） | 零实际 import，只挡真子包路径；要模块写全路径 |
| 文档入口 | `AGENTS.md` / `REPORT-LINES.md` / `CORE-MAP.md` | 6 份 `status: ARCHIVED` 的历史 SOP | 归档保留，不再作为接入依据 |
| 包导出 | `core/__init__`：8 个真子包 + runner（分组入口已删，P5-6） | 旧的 100+ 平铺导出（2026-11-26 随 shim 删除）；8 个懒加载分组（2026-11-27 删除） | 保持 ≤20 个常用入口 |

## 分层边界与依赖方向（core/ ↔ shared/）

```
r01…r20 角色工作台      （只能向下依赖，不许被 core/shared 反向导入）
        │
        ▼
shared/                 （跨角色共享运行时：role_runtime / governance / knowledge_pack …）
        │  只允许依赖 core.base，不得依赖 core 的产线子包
        ▼
core/base               （paths / workspace / project / protocol / registry）
        │
        ▼
core/<其余子包>          （data / sources / charts / claims / cards / report /
                          report_kernel / report_theme / prose / review / ingest / collectors）
```

- **core 内部**：`data/sources → claims/cards → report` 单向；`core.base` 不导入任何其它 core 子包。
- **shared → core.base 是唯一允许的跨层引用**（`shared/role_runtime.py`、`shared/governance.py`）；
  `core → shared` 禁止，否则基座等于被业务运行时绑架。
- **core → scripts 只允许「门禁复用」一种形态**，且必须写成 `from scripts.check_report_flow import …`；
  禁止 `sys.path.insert` 后裸导入（`scripts/__init__.py` 使绝对导入可用）。
- **scripts → core 单向**；`scripts/` 是门禁与生成器，不进产线运行路径。
- **业务词只活在项目/行业配置**：`shared/` 与 `core/` 不得出现行业线词（`scripts/check_business_terms.py` 是机器版本）。

## 使用规则

1. 新层合并前，先在表里把旧层改成 LEGACY，并写删除条件；空着不许合并。
2. 旧层删除后，同步删 `docs/_migration/wiring-debt.json` 对应项与本文对应行。
3. `wiring_truth --check` 与 `check_dead_code --check` 是这张表的机器版本；两者冲突时以机器为准。
