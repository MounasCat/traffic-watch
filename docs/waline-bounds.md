# Conditional monthly PV bounds · 站主累计计数的月度上下界

[AwakeFantasy](https://www.awakefantasy.top/traffic/) publishes a cumulative Waline counter with a timestamp for each reading. The [November forecast](https://github.com/MounasCat/traffic-watch/commit/d36a57da32559dcb7c4f18fdd819e791cd831e32) was fixed before the readings were disclosed. The counter brackets the month. It does not identify the exact monthly PV.

| Month in Asia/Shanghai | Lower bound | Upper bound |
| --- | ---: | ---: |
| 2026-07 | 62 | 66 |
| 2026-08 | 49 | 54 |
| 2026-09 | 165 | 169 |
| 2026-10 | 96 | 103 |
| **2026-11** | **47** | **57** |

All rows describe one site. They do not enter the exact-PV benchmark.

## 11 月的计算方法

[站主数据归档](https://github.com/AwakeFantasy/My_Blog/blob/b611527688b6023f58f7ab74d733dc1e22687570/data/site-traffic.json)使用带毫秒的 UTC 时间记录采样完成时刻。[采集脚本](https://github.com/AwakeFantasy/My_Blog/blob/7928d6de0d053716d870af223e9a16f562bdd539/tools/snapshot-waline-traffic.js)的日期按 Asia/Shanghai 生成。195 条快照的日期都与北京时间的采集时刻一致。6 月 10 日到 12 月 23 日横跨 197 天，缺少 8 月 7 日和 12 月 3 日。11 月 30 个日期齐全。观测时刻严格递增，未发现累计值下降。

| 月界附近的北京时间 | 累计 PV |
| --- | ---: |
| 2026-10-31 04:44:36.023 | 1,619 |
| 2026-11-01 03:56:58.728 | 1,624 |
| 2026-11-30 06:39:17.243 | 1,671 |
| 2026-12-01 14:47:15.543 | 1,676 |

假设计数器持续单调、未被重置或回填，且读取与写入时间戳没有跨月。11 月 1 日零点的计数介于 1,619 和 1,624 之间。12 月 1 日零点的计数介于 1,671 和 1,676 之间。因此，11 月至少增长 1,671 − 1,624 = 47，至多增长 1,676 − 1,619 = 57。快照之间发生并恢复的重置无法靠这些数据排除。

## 范围与限制

- 开始前的[源代码树](https://github.com/AwakeFantasy/My_Blog/tree/c468af5a3c3943fcc90b7f89ac1f3a53b22e9a5f)和月末前的[源代码树](https://github.com/AwakeFantasy/My_Blog/tree/7928d6de0d053716d870af223e9a16f562bdd539)有相同的 45 个 HTML 文件。均指向 www.awakefantasy.top，带统计所需页脚，且各加载一次站点计数脚本。
- [站点脚本](https://github.com/AwakeFantasy/My_Blog/blob/7928d6de0d053716d870af223e9a16f562bdd539/js/waline-metrics.js)为全部页面共用 /__waline_site_pv__，设置 update 为 true。文章计数另用各自路径，独立访客计数另用本地状态。[Waline 客户端 2.15.8](https://github.com/walinejs/waline/blob/1738654d7fc9edfbf214307e8adabb0af059000c/packages/client/src/pageview.ts)在 update 为真时提交浏览量更新。[公开图表](https://github.com/AwakeFantasy/My_Blog/blob/7928d6de0d053716d870af223e9a16f562bdd539/js/site-traffic-chart.js)读取归档里的 pv 字段。
- 两份静态代码树无法证明每次加载都成功执行，也无法确认后端过滤或去重策略。代码未按主机隔离计数。使用范围限于站主计数器在规定时间内的增量。

## Verify

Use Python 3.10 or later with the standard library.

```sh
python -m traffic_watch.waline_bounds
python -m traffic_watch.waline_bounds --download
python -m traffic_watch.waline_bounds --pages
```

The first command checks the manifest and recomputes the five intervals from the boundary readings. The download option retrieves the pinned archive and counting scripts from GitHub. The pages option checks two source trees and all 45 static HTML files, with a delay between requests. It reads source text without executing upstream code.

Pass the already frozen estimate as `--forecast NUMBER` to get the best and worst possible multiplicative error against the November interval. For positive forecast P and bounds [L,U], the minimum possible factor is max(1, L/P, P/U) and the maximum is max(P/L, U/P). An entire interval below 1.8 supports a robust pass. An interval crossing 1.8 leaves the outcome unresolved. Scoring against the midpoint would invent a label.

The source SHA-256 covers the exact data file. The projected checksum covers the chronological list of objects with date, capturedAt and pv. The HTML inventory checksum covers an ordered array of [path, Git blob ID] pairs sorted by path. Canonical JSON uses UTF-8, sorted object keys, compact separators, literal Unicode and a final LF. The source material belongs to its publishers. This package includes selected aggregate readings and citations, excluding original code and full snapshot archives.
