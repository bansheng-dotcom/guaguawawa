# Quality filter report

- input: **128**
- passed: **111**
- flagged: **17**

## Reason counts

- her_min<3: 10
- her_total<20: 9
- q_len<90: 5

## Flagged

| id | category | reasons | her_total | her_min | q_len |
|---|---|---|---:|---:|---:|
| G013 | 网聊邀约 | her_total<20, her_min<3 | 16 | 1 | 106 |
| G111 | 特殊场景 | her_total<20 | 19 | 3 | 149 |
| G201 | 开场搭讪 | her_min<3 | 33 | 1 | 141 |
| G202 | 开场搭讪 | her_total<20, her_min<3 | 19 | 0 | 123 |
| G203 | 开场搭讪 | her_min<3 | 30 | 1 | 104 |
| G207 | 心态学员卡点 | her_min<3 | 24 | 0 | 116 |
| G208 | 心态学员卡点 | her_min<3 | 31 | 1 | 111 |
| G216 | 展示面形象 | her_min<3 | 29 | 2 | 114 |
| G219 | 网聊邀约 | her_total<20 | 18 | 3 | 97 |
| G321 | 废物测试框架 | q_len<90 | 22 | 6 | 81 |
| G322 | 约会中 | q_len<90 | 24 | 5 | 84 |
| G326 | 安全边界 | her_total<20, q_len<90 | 15 | 3 | 76 |
| G337 | 网聊邀约 | q_len<90 | 22 | 4 | 83 |
| G402 | 社交圈竞争 | her_total<20, her_min<3 | 15 | 2 | 135 |
| G409 | 心态学员卡点 | her_total<20, her_min<3 | 12 | 1 | 98 |
| G426 | 心态学员卡点 | her_total<20 | 19 | 4 | 111 |
| G431 | 收号转场 | her_total<20, her_min<3, q_len<90 | 15 | 0 | 87 |
