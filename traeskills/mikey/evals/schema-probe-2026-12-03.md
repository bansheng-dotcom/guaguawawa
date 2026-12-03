# schemas + sources + claims 验收（2026-12-03）

## 用例

1. 三个 schema 可解析，claim 必填 `quote`，source 必填 `sha256`。
2. `references/sources.json` 覆盖 book/materials/cards，每条 64 位小写 sha256。
3. `references/claims.jsonl` ≥144 条，48 张卡每卡 ≥3 条。
4. 所有 `quote` 必须是卡内逐字子串。
5. 负向：伪造 quote 被拒；缺 sha256 被拒；claim_type 越界被拒。

## 通过线

- `schema.Tests.ps1` 全过（7 个断言点）。
- sources 哈希齐全；claims ≥144 且 48 卡覆盖。
- validate 第 21 节全绿。
