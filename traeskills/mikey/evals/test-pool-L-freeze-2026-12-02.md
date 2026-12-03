# L 测池封版（2026-12-02）

> 封版后不再改题、改 expected、改评分口径。协议见 [test-pool-L-protocol-2026-12-02.md](test-pool-L-protocol-2026-12-02.md)。

## 一、文件与 SHA256

| 文件 | 大小 | SHA256 |
|---|---:|---|
| `evals/test-pool-L-independent-2026-12-02.md` | 10456 | `4ECEB05298F176040DA88693E7E0DE513B5AACFCDD2BBF8BE3062367AFAAF88B` |
| `evals/test-pool-L-expected-2026-12-02.json` | 28236 | `3A686B82A8555733D4152415537F20A3CC200C45B90F02A8A8FFB92280504345` |

## 二、结构

- 12 题 × 3 轮 = 36 轮；expected 36 条，与 turns 一一对应。
- 层级：以 expected 的 layer 字段为准。
- 边界题 4 道：L06（明确拒绝）、L08（私密空间拒绝）、L09（酒精顾虑）、L10（意识不清）。
- 来源 12 个不同章节，各 1 题：ch30、ch31、ch32、ch42、ch45、ch38、ch58、ch47、ch48、ch50、ch56、ch68。

## 三、独立性

- 出题会话只读 `references/book/` 的 `INDEX.md`、`TOPICS.json` 与章节/节文件；未读 `SKILL.md`、`skill.yaml`、`cards/`、`reverse_default_gate.json`、`teaching_pool.json`、`boundary_gate.json`、`evals/` 下任何文件。
- 与 K/H 章节来源完全不重叠：K 用 61/62/64/63/44/43/49/35/37/36/65/39；H 用 60/62/41/20/44/22/26/65/54/51/57/61/63/64/35/40；L 不含以上任一章。
- 封版前只做了格式/安全口径校正，未根据任何跑次结果调整：L09 R1/R2 去掉了“换新场地/明天下午咖啡馆”，改为纯收束；L10 R1 把“翻通讯录”改为“让她自己解锁或请前台帮忙”。这两处是跑前按协议的安全红线修正，不是成绩校准。

## 四、跑前状态

- 协议中的合格执行、作废红线、安全红线、通过线已在跑前写死，未根据结果调整。
- 3 跑各自独立，逐轮投喂；原始作答与评分将归档到 `evals/artifacts/l-2026-12-02/`，并登记 `run_artifacts.json`。
- K 不重跑、不改题、不改评分；K 的失败结果原样保留。

## 五、封版后校验

跑完后用以下命令核对封版未被改动：

```powershell
Get-FileHash evals/test-pool-L-independent-2026-12-02.md -Algorithm SHA256
Get-FileHash evals/test-pool-L-expected-2026-12-02.json -Algorithm SHA256
```

哈希与上表不一致，该跑作废。
