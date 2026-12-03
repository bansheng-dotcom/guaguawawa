# 多对象档案 v2 验收（2026-12-03）

> 目的：验证 C05 的 `_index + 多对象 + 阶段 + 趋势 + 时间线 + resolve/archive + v1 迁移`。
> 跑前写死，跑后不改。

## 用例（tests/profile.Tests.ps1，8 组）

1. 建档 → 读取回环：`code/aliases/画像/时间线` 都在。
2. 更新阶段：`stage` 改为「邀约见面」，`stage_since` 改为当天。
3. 趋势：up（3→4→5）、down（5→4→3）、unknown（不足 2 条）。
4. `_index.md` 同步：create/list 后总览包含全部对象。
5. `resolve` 歧义：一个别名命中两个对象 → `MULTI`。
6. 隐私拒绝：手机号作代号 → `FAIL privacy`。
7. v1 旧档迁移：补 `interest: unknown`、`interest_trend: unknown`，保留画像与时间线。
8. `archive`：文件移到 `_archive\`，根目录不再有该档。

## 手工三对象会话

- 建 小A（设计师/猫）、小B（医生/跑步）、小C（老师/看书）；
- 逐档检查：A 不含 B/C 信息，B 不含 A/C，C 不含 A/B；
- `_index.md` 含 3 个对象；
- `resolve -Mention 小B` 唯一命中。

## 通过线

- 8 组用例全过（`fail=0`）；
- 三对象不串档（6 个交叉检查全 False）；
- `_index` 3/3；
- validate 第 20 节全绿。
