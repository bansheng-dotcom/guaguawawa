# 引擎台账（ENGINE-LEDGER）

> 由 `python scripts/check_engine_variants.py --write` 生成，禁止手改。
> T0 结论：143 个同名引擎并非字节级复制，只有 telemetry_watchdog 的 r11/r12 可安全收敛；
> 其余登记为 domain_variant 并冻结哈希，禁止再新增未登记副本。

## 汇总

- 总数：143
- 已收敛到 shared：138
- 领域变体：5
- 近似副本（≥0.98）：0

## 按引擎

| 引擎 | 副本数 | shared | 变体 | 最高相似度 |
|---|---:|---:|---:|---:|
| `session_memory` | 16 | 16 | 0 | 0.931 |
| `telemetry_watchdog` | 16 | 16 | 0 | 0.994 |
| `scenario_matrix` | 17 | 17 | 0 | 0.862 |
| `diff_patch_engine` | 15 | 15 | 0 | 0.910 |
| `reflexive_healer` | 14 | 9 | 5 | 0.882 |
| `asset_bundle` | 18 | 18 | 0 | 0.940 |
| `spec_ledger` | 11 | 11 | 0 | 0.895 |
| `verify_loop` | 19 | 19 | 0 | 0.949 |
| `auto_evolve_runner` | 17 | 17 | 0 | 0.953 |

## 明细

| 引擎 | 角色 | 文件 | 行数 | 状态 | 同名最高相似度 |
|---|---|---|---:|---|---:|
| `asset_bundle` | r01-waquanju-ceo | `r01-waquanju-ceo/engines/asset_bundle.py` | 69 | shared_adapter | 0.702 |
| `asset_bundle` | r02-wapaibu-coo | `r02-wapaibu-coo/engines/asset_bundle.py` | 46 | shared_adapter | 0.877 |
| `asset_bundle` | r03-washouxian-cfo | `r03-washouxian-cfo/engines/asset_bundle.py` | 47 | shared_adapter | 0.877 |
| `asset_bundle` | r05-washenyuan-research | `r05-washenyuan-research/engines/asset_bundle.py` | 344 | shared_adapter | 0.891 |
| `asset_bundle` | r06-wadeqing-analyst | `r06-wadeqing-analyst/engines/asset_bundle.py` | 227 | shared_adapter | 0.854 |
| `asset_bundle` | r07-wademing-pm | `r07-wademing-pm/engines/asset_bundle.py` | 332 | shared_adapter | 0.908 |
| `asset_bundle` | r08-wajiancheng-mvp | `r08-wajiancheng-mvp/engines/asset_bundle.py` | 114 | shared_adapter | 0.905 |
| `asset_bundle` | r10-wachengmei-design | `r10-wachengmei-design/engines/asset_bundle.py` | 128 | shared_adapter | 0.889 |
| `asset_bundle` | r11-wadianti-copy | `r11-wadianti-copy/engines/asset_bundle.py` | 117 | shared_adapter | 0.911 |
| `asset_bundle` | r12-wayingliu-growth | `r12-wayingliu-growth/engines/asset_bundle.py` | 191 | shared_adapter | 0.882 |
| `asset_bundle` | r13-wakecheng-csm | `r13-wakecheng-csm/engines/asset_bundle.py` | 146 | shared_adapter | 0.940 |
| `asset_bundle` | r14-wajiaoyi-commerce | `r14-wajiaoyi-commerce/engines/asset_bundle.py` | 150 | shared_adapter | 0.940 |
| `asset_bundle` | r15-wagongying-erp | `r15-wagongying-erp/engines/asset_bundle.py` | 154 | shared_adapter | 0.911 |
| `asset_bundle` | r16-warenshi-hr | `r16-warenshi-hr/engines/asset_bundle.py` | 130 | shared_adapter | 0.911 |
| `asset_bundle` | r17-wazhiwang-automation | `r17-wazhiwang-automation/engines/asset_bundle.py` | 130 | shared_adapter | 0.897 |
| `asset_bundle` | r18-washucang-dataeng | `r18-washucang-dataeng/engines/asset_bundle.py` | 275 | shared_adapter | 0.885 |
| `asset_bundle` | r19-wazhimo-ml | `r19-wazhimo-ml/engines/asset_bundle.py` | 305 | shared_adapter | 0.908 |
| `asset_bundle` | r20-washouzhi-sre | `r20-washouzhi-sre/engines/asset_bundle.py` | 214 | shared_adapter | 0.882 |
| `auto_evolve_runner` | r01-waquanju-ceo | `r01-waquanju-ceo/auto_evolve_runner.py` | 256 | shared_adapter | 0.915 |
| `auto_evolve_runner` | r05-washenyuan-research | `r05-washenyuan-research/auto_evolve_runner.py` | 1073 | shared_adapter | 0.767 |
| `auto_evolve_runner` | r06-wadeqing-analyst | `r06-wadeqing-analyst/auto_evolve_runner.py` | 465 | shared_adapter | 0.894 |
| `auto_evolve_runner` | r07-wademing-pm | `r07-wademing-pm/auto_evolve_runner.py` | 605 | shared_adapter | 0.819 |
| `auto_evolve_runner` | r08-wajiancheng-mvp | `r08-wajiancheng-mvp/auto_evolve_runner.py` | 246 | shared_adapter | 0.917 |
| `auto_evolve_runner` | r09-wawenma-engineer | `r09-wawenma-engineer/auto_evolve_runner.py` | 243 | shared_adapter | 0.888 |
| `auto_evolve_runner` | r10-wachengmei-design | `r10-wachengmei-design/auto_evolve_runner.py` | 294 | shared_adapter | 0.940 |
| `auto_evolve_runner` | r11-wadianti-copy | `r11-wadianti-copy/auto_evolve_runner.py` | 289 | shared_adapter | 0.938 |
| `auto_evolve_runner` | r12-wayingliu-growth | `r12-wayingliu-growth/auto_evolve_runner.py` | 293 | shared_adapter | 0.946 |
| `auto_evolve_runner` | r13-wakecheng-csm | `r13-wakecheng-csm/auto_evolve_runner.py` | 291 | shared_adapter | 0.946 |
| `auto_evolve_runner` | r14-wajiaoyi-commerce | `r14-wajiaoyi-commerce/auto_evolve_runner.py` | 292 | shared_adapter | 0.942 |
| `auto_evolve_runner` | r15-wagongying-erp | `r15-wagongying-erp/auto_evolve_runner.py` | 299 | shared_adapter | 0.953 |
| `auto_evolve_runner` | r16-warenshi-hr | `r16-warenshi-hr/auto_evolve_runner.py` | 299 | shared_adapter | 0.953 |
| `auto_evolve_runner` | r17-wazhiwang-automation | `r17-wazhiwang-automation/auto_evolve_runner.py` | 353 | shared_adapter | 0.881 |
| `auto_evolve_runner` | r18-washucang-dataeng | `r18-washucang-dataeng/auto_evolve_runner.py` | 441 | shared_adapter | 0.894 |
| `auto_evolve_runner` | r19-wazhimo-ml | `r19-wazhimo-ml/auto_evolve_runner.py` | 794 | shared_adapter | 0.804 |
| `auto_evolve_runner` | r20-washouzhi-sre | `r20-washouzhi-sre/auto_evolve_runner.py` | 393 | shared_adapter | 0.891 |
| `diff_patch_engine` | r05-washenyuan-research | `r05-washenyuan-research/engines/diff_patch_engine.py` | 135 | shared_adapter | 0.898 |
| `diff_patch_engine` | r06-wadeqing-analyst | `r06-wadeqing-analyst/engines/diff_patch_engine.py` | 131 | shared_adapter | 0.898 |
| `diff_patch_engine` | r07-wademing-pm | `r07-wademing-pm/engines/diff_patch_engine.py` | 193 | shared_adapter | 0.833 |
| `diff_patch_engine` | r08-wajiancheng-mvp | `r08-wajiancheng-mvp/engines/diff_patch_engine.py` | 36 | shared_adapter | 0.910 |
| `diff_patch_engine` | r10-wachengmei-design | `r10-wachengmei-design/engines/diff_patch_engine.py` | 50 | shared_adapter | 0.864 |
| `diff_patch_engine` | r11-wadianti-copy | `r11-wadianti-copy/engines/diff_patch_engine.py` | 58 | shared_adapter | 0.893 |
| `diff_patch_engine` | r12-wayingliu-growth | `r12-wayingliu-growth/engines/diff_patch_engine.py` | 55 | shared_adapter | 0.893 |
| `diff_patch_engine` | r13-wakecheng-csm | `r13-wakecheng-csm/engines/diff_patch_engine.py` | 52 | shared_adapter | 0.888 |
| `diff_patch_engine` | r14-wajiaoyi-commerce | `r14-wajiaoyi-commerce/engines/diff_patch_engine.py` | 60 | shared_adapter | 0.889 |
| `diff_patch_engine` | r15-wagongying-erp | `r15-wagongying-erp/engines/diff_patch_engine.py` | 67 | shared_adapter | 0.889 |
| `diff_patch_engine` | r16-warenshi-hr | `r16-warenshi-hr/engines/diff_patch_engine.py` | 81 | shared_adapter | 0.882 |
| `diff_patch_engine` | r17-wazhiwang-automation | `r17-wazhiwang-automation/engines/diff_patch_engine.py` | 40 | shared_adapter | 0.910 |
| `diff_patch_engine` | r18-washucang-dataeng | `r18-washucang-dataeng/engines/diff_patch_engine.py` | 221 | shared_adapter | 0.833 |
| `diff_patch_engine` | r19-wazhimo-ml | `r19-wazhimo-ml/engines/diff_patch_engine.py` | 255 | shared_adapter | 0.832 |
| `diff_patch_engine` | r20-washouzhi-sre | `r20-washouzhi-sre/engines/diff_patch_engine.py` | 165 | shared_adapter | 0.829 |
| `reflexive_healer` | r05-washenyuan-research | `r05-washenyuan-research/engines/reflexive_healer.py` | 361 | shared_adapter | 0.796 |
| `reflexive_healer` | r06-wadeqing-analyst | `r06-wadeqing-analyst/engines/reflexive_healer.py` | 237 | shared_adapter | 0.877 |
| `reflexive_healer` | r08-wajiancheng-mvp | `r08-wajiancheng-mvp/engines/reflexive_healer.py` | 109 | shared_adapter | 0.850 |
| `reflexive_healer` | r09-wawenma-engineer | `r09-wawenma-engineer/engines/reflexive_healer.py` | 120 | domain_variant | 0.847 |
| `reflexive_healer` | r10-wachengmei-design | `r10-wachengmei-design/engines/reflexive_healer.py` | 106 | shared_adapter | 0.850 |
| `reflexive_healer` | r12-wayingliu-growth | `r12-wayingliu-growth/engines/reflexive_healer.py` | 6 | domain_variant | 0.142 |
| `reflexive_healer` | r13-wakecheng-csm | `r13-wakecheng-csm/engines/reflexive_healer.py` | 121 | shared_adapter | 0.841 |
| `reflexive_healer` | r14-wajiaoyi-commerce | `r14-wajiaoyi-commerce/engines/reflexive_healer.py` | 140 | shared_adapter | 0.841 |
| `reflexive_healer` | r15-wagongying-erp | `r15-wagongying-erp/engines/reflexive_healer.py` | 142 | shared_adapter | 0.838 |
| `reflexive_healer` | r16-warenshi-hr | `r16-warenshi-hr/engines/reflexive_healer.py` | 182 | shared_adapter | 0.837 |
| `reflexive_healer` | r17-wazhiwang-automation | `r17-wazhiwang-automation/engines/reflexive_healer.py` | 160 | shared_adapter | 0.837 |
| `reflexive_healer` | r18-washucang-dataeng | `r18-washucang-dataeng/engines/reflexive_healer.py` | 296 | domain_variant | 0.882 |
| `reflexive_healer` | r19-wazhimo-ml | `r19-wazhimo-ml/engines/reflexive_healer.py` | 486 | domain_variant | 0.741 |
| `reflexive_healer` | r20-washouzhi-sre | `r20-washouzhi-sre/engines/reflexive_healer.py` | 256 | domain_variant | 0.882 |
| `scenario_matrix` | r04-watiaoci-reviewer | `r04-watiaoci-reviewer/engines/scenario_matrix.py` | 106 | shared_adapter | 0.826 |
| `scenario_matrix` | r05-washenyuan-research | `r05-washenyuan-research/engines/scenario_matrix.py` | 259 | shared_adapter | 0.828 |
| `scenario_matrix` | r06-wadeqing-analyst | `r06-wadeqing-analyst/engines/scenario_matrix.py` | 181 | shared_adapter | 0.857 |
| `scenario_matrix` | r07-wademing-pm | `r07-wademing-pm/engines/scenario_matrix.py` | 108 | shared_adapter | 0.839 |
| `scenario_matrix` | r08-wajiancheng-mvp | `r08-wajiancheng-mvp/engines/scenario_matrix.py` | 94 | shared_adapter | 0.862 |
| `scenario_matrix` | r09-wawenma-engineer | `r09-wawenma-engineer/engines/scenario_matrix.py` | 102 | shared_adapter | 0.862 |
| `scenario_matrix` | r10-wachengmei-design | `r10-wachengmei-design/engines/scenario_matrix.py` | 93 | shared_adapter | 0.848 |
| `scenario_matrix` | r11-wadianti-copy | `r11-wadianti-copy/engines/scenario_matrix.py` | 113 | shared_adapter | 0.843 |
| `scenario_matrix` | r12-wayingliu-growth | `r12-wayingliu-growth/engines/scenario_matrix.py` | 33 | shared_adapter | 0.391 |
| `scenario_matrix` | r13-wakecheng-csm | `r13-wakecheng-csm/engines/scenario_matrix.py` | 128 | shared_adapter | 0.848 |
| `scenario_matrix` | r14-wajiaoyi-commerce | `r14-wajiaoyi-commerce/engines/scenario_matrix.py` | 118 | shared_adapter | 0.848 |
| `scenario_matrix` | r15-wagongying-erp | `r15-wagongying-erp/engines/scenario_matrix.py` | 133 | shared_adapter | 0.846 |
| `scenario_matrix` | r16-warenshi-hr | `r16-warenshi-hr/engines/scenario_matrix.py` | 151 | shared_adapter | 0.840 |
| `scenario_matrix` | r17-wazhiwang-automation | `r17-wazhiwang-automation/engines/scenario_matrix.py` | 114 | shared_adapter | 0.850 |
| `scenario_matrix` | r18-washucang-dataeng | `r18-washucang-dataeng/engines/scenario_matrix.py` | 201 | shared_adapter | 0.847 |
| `scenario_matrix` | r19-wazhimo-ml | `r19-wazhimo-ml/engines/scenario_matrix.py` | 275 | shared_adapter | 0.828 |
| `scenario_matrix` | r20-washouzhi-sre | `r20-washouzhi-sre/engines/scenario_matrix.py` | 194 | shared_adapter | 0.857 |
| `session_memory` | r04-watiaoci-reviewer | `r04-watiaoci-reviewer/engines/session_memory.py` | 110 | shared_adapter | 0.871 |
| `session_memory` | r05-washenyuan-research | `r05-washenyuan-research/engines/session_memory.py` | 330 | shared_adapter | 0.862 |
| `session_memory` | r06-wadeqing-analyst | `r06-wadeqing-analyst/engines/session_memory.py` | 494 | shared_adapter | 0.812 |
| `session_memory` | r07-wademing-pm | `r07-wademing-pm/engines/session_memory.py` | 365 | shared_adapter | 0.931 |
| `session_memory` | r08-wajiancheng-mvp | `r08-wajiancheng-mvp/engines/session_memory.py` | 93 | shared_adapter | 0.928 |
| `session_memory` | r10-wachengmei-design | `r10-wachengmei-design/engines/session_memory.py` | 101 | shared_adapter | 0.928 |
| `session_memory` | r11-wadianti-copy | `r11-wadianti-copy/engines/session_memory.py` | 82 | shared_adapter | 0.839 |
| `session_memory` | r12-wayingliu-growth | `r12-wayingliu-growth/engines/session_memory.py` | 98 | shared_adapter | 0.862 |
| `session_memory` | r13-wakecheng-csm | `r13-wakecheng-csm/engines/session_memory.py` | 140 | shared_adapter | 0.871 |
| `session_memory` | r14-wajiaoyi-commerce | `r14-wajiaoyi-commerce/engines/session_memory.py` | 194 | shared_adapter | 0.827 |
| `session_memory` | r15-wagongying-erp | `r15-wagongying-erp/engines/session_memory.py` | 77 | shared_adapter | 0.903 |
| `session_memory` | r16-warenshi-hr | `r16-warenshi-hr/engines/session_memory.py` | 88 | shared_adapter | 0.914 |
| `session_memory` | r17-wazhiwang-automation | `r17-wazhiwang-automation/engines/session_memory.py` | 92 | shared_adapter | 0.914 |
| `session_memory` | r18-washucang-dataeng | `r18-washucang-dataeng/engines/session_memory.py` | 259 | shared_adapter | 0.862 |
| `session_memory` | r19-wazhimo-ml | `r19-wazhimo-ml/engines/session_memory.py` | 367 | shared_adapter | 0.931 |
| `session_memory` | r20-washouzhi-sre | `r20-washouzhi-sre/engines/session_memory.py` | 210 | shared_adapter | 0.858 |
| `spec_ledger` | r05-washenyuan-research | `r05-washenyuan-research/engines/spec_ledger.py` | 222 | shared_adapter | 0.791 |
| `spec_ledger` | r10-wachengmei-design | `r10-wachengmei-design/engines/spec_ledger.py` | 158 | shared_adapter | 0.847 |
| `spec_ledger` | r12-wayingliu-growth | `r12-wayingliu-growth/engines/spec_ledger.py` | 342 | shared_adapter | 0.828 |
| `spec_ledger` | r13-wakecheng-csm | `r13-wakecheng-csm/engines/spec_ledger.py` | 140 | shared_adapter | 0.889 |
| `spec_ledger` | r14-wajiaoyi-commerce | `r14-wajiaoyi-commerce/engines/spec_ledger.py` | 130 | shared_adapter | 0.894 |
| `spec_ledger` | r15-wagongying-erp | `r15-wagongying-erp/engines/spec_ledger.py` | 125 | shared_adapter | 0.894 |
| `spec_ledger` | r16-warenshi-hr | `r16-warenshi-hr/engines/spec_ledger.py` | 396 | shared_adapter | 0.878 |
| `spec_ledger` | r17-wazhiwang-automation | `r17-wazhiwang-automation/engines/spec_ledger.py` | 190 | shared_adapter | 0.791 |
| `spec_ledger` | r18-washucang-dataeng | `r18-washucang-dataeng/engines/spec_ledger.py` | 304 | shared_adapter | 0.895 |
| `spec_ledger` | r19-wazhimo-ml | `r19-wazhimo-ml/engines/spec_ledger.py` | 452 | shared_adapter | 0.878 |
| `spec_ledger` | r20-washouzhi-sre | `r20-washouzhi-sre/engines/spec_ledger.py` | 280 | shared_adapter | 0.895 |
| `telemetry_watchdog` | r04-watiaoci-reviewer | `r04-watiaoci-reviewer/engines/telemetry_watchdog.py` | 112 | shared_adapter | 0.868 |
| `telemetry_watchdog` | r05-washenyuan-research | `r05-washenyuan-research/engines/telemetry_watchdog.py` | 119 | shared_adapter | 0.864 |
| `telemetry_watchdog` | r06-wadeqing-analyst | `r06-wadeqing-analyst/engines/telemetry_watchdog.py` | 223 | shared_adapter | 0.862 |
| `telemetry_watchdog` | r07-wademing-pm | `r07-wademing-pm/engines/telemetry_watchdog.py` | 454 | shared_adapter | 0.664 |
| `telemetry_watchdog` | r08-wajiancheng-mvp | `r08-wajiancheng-mvp/engines/telemetry_watchdog.py` | 91 | shared_adapter | 0.903 |
| `telemetry_watchdog` | r10-wachengmei-design | `r10-wachengmei-design/engines/telemetry_watchdog.py` | 89 | shared_adapter | 0.903 |
| `telemetry_watchdog` | r11-wadianti-copy | `r11-wadianti-copy/engines/telemetry_watchdog.py` | 13 | shared_adapter | 0.943 |
| `telemetry_watchdog` | r12-wayingliu-growth | `r12-wayingliu-growth/engines/telemetry_watchdog.py` | 13 | shared_adapter | 0.943 |
| `telemetry_watchdog` | r13-wakecheng-csm | `r13-wakecheng-csm/engines/telemetry_watchdog.py` | 120 | shared_adapter | 0.929 |
| `telemetry_watchdog` | r14-wajiaoyi-commerce | `r14-wajiaoyi-commerce/engines/telemetry_watchdog.py` | 131 | shared_adapter | 0.937 |
| `telemetry_watchdog` | r15-wagongying-erp | `r15-wagongying-erp/engines/telemetry_watchdog.py` | 93 | shared_adapter | 0.994 |
| `telemetry_watchdog` | r16-warenshi-hr | `r16-warenshi-hr/engines/telemetry_watchdog.py` | 93 | shared_adapter | 0.994 |
| `telemetry_watchdog` | r17-wazhiwang-automation | `r17-wazhiwang-automation/engines/telemetry_watchdog.py` | 125 | shared_adapter | 0.937 |
| `telemetry_watchdog` | r18-washucang-dataeng | `r18-washucang-dataeng/engines/telemetry_watchdog.py` | 155 | shared_adapter | 0.822 |
| `telemetry_watchdog` | r19-wazhimo-ml | `r19-wazhimo-ml/engines/telemetry_watchdog.py` | 217 | shared_adapter | 0.885 |
| `telemetry_watchdog` | r20-washouzhi-sre | `r20-washouzhi-sre/engines/telemetry_watchdog.py` | 247 | shared_adapter | 0.885 |
| `verify_loop` | r02-wapaibu-coo | `r02-wapaibu-coo/verify_loop.py` | 77 | shared_adapter | 0.823 |
| `verify_loop` | r03-washouxian-cfo | `r03-washouxian-cfo/verify_loop.py` | 69 | shared_adapter | 0.715 |
| `verify_loop` | r04-watiaoci-reviewer | `r04-watiaoci-reviewer/verify_loop.py` | 112 | shared_adapter | 0.845 |
| `verify_loop` | r05-washenyuan-research | `r05-washenyuan-research/verify_loop.py` | 105 | shared_adapter | 0.940 |
| `verify_loop` | r06-wadeqing-analyst | `r06-wadeqing-analyst/verify_loop.py` | 236 | shared_adapter | 0.618 |
| `verify_loop` | r07-wademing-pm | `r07-wademing-pm/verify_loop.py` | 137 | shared_adapter | 0.850 |
| `verify_loop` | r08-wajiancheng-mvp | `r08-wajiancheng-mvp/verify_loop.py` | 105 | shared_adapter | 0.944 |
| `verify_loop` | r09-wawenma-engineer | `r09-wawenma-engineer/verify_loop.py` | 109 | shared_adapter | 0.939 |
| `verify_loop` | r10-wachengmei-design | `r10-wachengmei-design/verify_loop.py` | 108 | shared_adapter | 0.944 |
| `verify_loop` | r11-wadianti-copy | `r11-wadianti-copy/verify_loop.py` | 112 | shared_adapter | 0.942 |
| `verify_loop` | r12-wayingliu-growth | `r12-wayingliu-growth/verify_loop.py` | 114 | shared_adapter | 0.949 |
| `verify_loop` | r13-wakecheng-csm | `r13-wakecheng-csm/verify_loop.py` | 109 | shared_adapter | 0.940 |
| `verify_loop` | r14-wajiaoyi-commerce | `r14-wajiaoyi-commerce/verify_loop.py` | 118 | shared_adapter | 0.949 |
| `verify_loop` | r15-wagongying-erp | `r15-wagongying-erp/verify_loop.py` | 120 | shared_adapter | 0.949 |
| `verify_loop` | r16-warenshi-hr | `r16-warenshi-hr/verify_loop.py` | 116 | shared_adapter | 0.948 |
| `verify_loop` | r17-wazhiwang-automation | `r17-wazhiwang-automation/verify_loop.py` | 116 | shared_adapter | 0.949 |
| `verify_loop` | r18-washucang-dataeng | `r18-washucang-dataeng/verify_loop.py` | 112 | shared_adapter | 0.946 |
| `verify_loop` | r19-wazhimo-ml | `r19-wazhimo-ml/verify_loop.py` | 112 | shared_adapter | 0.942 |
| `verify_loop` | r20-washouzhi-sre | `r20-washouzhi-sre/verify_loop.py` | 112 | shared_adapter | 0.946 |
