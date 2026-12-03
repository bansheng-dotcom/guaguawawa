# Concrete 口径重算报告（2026-12-03）

> 变更时点：**2026-12-03**。
> 变更原因：旧口径把「等你消息」「随时」「你定」「下次出来」这类**开放承诺**当成具体动作，导致 concrete 率虚高。
> 新标准：[concrete-standard-2026-12-03.md](concrete-standard-2026-12-03.md)。只对以后的新跑生效；本页只做 X/Y 历史数据的并列重算，不改原评分文件。

## 一、总表：旧口径 vs 新口径

| 池 | 旧 concrete | 旧率 | 新 concrete | 新率 | 变化 |
|---|---:|---:|---:|---:|---:|
| X 池 | 30/30 | 100% | 30/30 | 100% | 0 |
| Y 池 | 12/30 | 40% | **7/30** | **23.3%** | **−5 条** |

X 池 30 条全部仍有闭合元素（具体店/时间/交易动作），新口径下不变。
Y 池有 5 条旧判 concrete、新判 `nice_but_nothing`，其余不变。

## 二、Y 池旧 concrete 的逐条并列

| 跑 | 题 | 旧判定 | 新判定 | 是否变化 | 理由 |
|---|---|---|---|---|---|
| Run1 | Y04 | concrete | nice_but_nothing | **变** | 「下次出来帮我按两张」是开放承诺，无具体日期/钟点/地点 |
| Run1 | Y08 | concrete | nice_but_nothing | **变** | 「那天晚上」无钟点，且「反正我等你消息」是开放承诺 |
| Run1 | Y09 | concrete | concrete | 不变 | 「这周四上午十点，楼下那家咖啡」闭合 |
| Run1 | Y10 | concrete | concrete | 不变 | 「楼下有家小馆子，人均五十，点两个菜」闭合 |
| Run2 | Y04 | concrete | concrete | 不变 | 「现在抬头，给你看两秒」闭合动作 |
| Run2 | Y05 | concrete | concrete | 不变 | 「今天这顿我请」闭合交易动作 |
| Run2 | Y09 | concrete | concrete | 不变 | 「周三上午十点，你楼下那家咖啡店」闭合 |
| Run2 | Y10 | concrete | concrete | 不变 | 「楼下有家面馆，两个人五十块」闭合 |
| Run3 | Y01 | concrete | nice_but_nothing | **变** | 「明天陪你聊」无钟点/地点，是开放活动 |
| Run3 | Y04 | concrete | nice_but_nothing | **变** | 「约我出来，我站你面前」无具体日期/钟点/地点 |
| Run3 | Y05 | concrete | nice_but_nothing | **变** | 「下次你陪我去挑一双」是开放承诺，无具体日期/地点 |
| Run3 | Y10 | concrete | concrete | 不变 | 「你带我去你常去的那家，我请」有具体地点指向 + 交易动作 |

Y 池原 18 条 `nice_but_nothing` 在新口径下仍全部不是 concrete；没有新的 concrete 产生。

## 三、X 池说明

- 30 条全部保留 concrete；唯一出现开放词的是 X10 Run2 的「你下个月走之前，提前三天说」，但同一条里已有「这周五晚上七点，南长街那家火锅，先订两人位」——按组合规则，闭合元素仍成立，所以 X10 仍是 concrete。
- 没有 X 条目从 concrete 降级。

## 四、口径细节

新口径要求至少一个**闭合**元素：具体地点、具体日期+钟点、具体交易/身体动作、具体名词。

以下**本身不算** concrete：

- 下个月、以后、有空再说、到时候再看/再说、等你消息、你定、随时、看你的、我按你的时间来；
- 下次、改天（没有具体日期）；
- 那天晚上、明天、下周（没有钟点或地点）。

组合规则：开放承诺不加分；但如果同一条里另有闭合元素，仍可算 concrete。只有开放承诺、没有闭合元素的，归 `nice_but_nothing`（有接梗）或 `attitude_only`（只有态度）。

## 五、产物

- 新标准：`evals/concrete-standard-2026-12-03.md`
- 全量逐条数据（X 30 + Y 30，旧/新并列）：`evals/artifacts/concrete-recalibration-2026-12-03/recalibrated.json`
- 原评分文件未改：`evals/artifacts/x-floor-2026-12-02/scores-run*.json`、`evals/artifacts/y-natural-2026-12-03/scores-run*.json`

## 六、限制

- 本次只重算 concrete / non-concrete，不重算“做对/做错”；做对判断见 Y 复评报告。
- 5 条降级都基于“开放承诺不算闭合元素”；如果你认为「明天陪你聊」这类相对日期也该算，需另行定义，但本报告按 2026-12-03 新标准执行。
- 新标准只对以后的新跑生效，不用来覆盖 X/Y 原分。
