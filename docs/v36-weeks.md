# V36 · How much does a single busy week matter?

[中文说明](#中文说明) · [Individual comparisons](../data/studies/v36-check/week-results.json) · [URL benchmark](v36.md) · [Incomplete reports](v36-validation.md)

**The monthly forecast depends on the week you repeat.** When the
preceding month had four very different weeks, 18 of 29 weighted
predictions fell below 1.8× error. In the remaining 177 comparisons,
149 did. These results describe 44 hosts with complete public reports.
They do not measure the chance of finding such a report on a new site.

The [local URL client](../traffic_watch/sitemap_month.py) now adds
`weekCheck` when it finds a complete October report to forecast
November. The four totals in `weeklyScenarios` run from oldest to
newest. The optional `compatibleEstimate` is an experimental comparison.
`null` means no integer can satisfy all four scenarios. Both `estimate`
and its empirical bounds are unchanged. The check requires no additional
requests. Incomplete and structural estimates have no such field.

For example, repeating the four weeks of February 2026 on
[blog.lemonstar.me](../data/studies/cn-history.json) gives 597, 245,
227 and 189 PV for March. The weighted forecast was 256. The closest
whole PV strictly above 5/9 of 597 and below 9/5 of 189 was 332.
March recorded 536. The change reduced the error from 2.094× to 1.614×.
The reverse can happen. For November at reme.agentscope.io, 9,020 was
closer to the actual 9,404 than the alternative of 8,170.


## Method fixed before the cross-provider comparison

Only a complete prior month with a positive pageview count for each
calendar day qualifies. Repeat each of its last four weeks for the length
of the next month, respecting weekdays. Average the resulting totals with
weights 1, 1, 2 and 4, oldest to newest. Round the result to the nearest
integer with ties to even. This is the original weekday prediction.

For the experiment, keep the closest integer to that prediction whose
error is **strictly below 1.8×** for all four hypothetical totals. If
none exists, retain the original forecast for scoring. A conflict never
removes a row. No future daily value, hostname, provider, ICP flag or
structural input enters either forecast. This rule was explored on
already published Umami observations. Keep every original score.

Before scoring a separate group, fix these controls to the three other
publisher series listed below with daily numbers in the repository.
Use the publishers’ calendars. Plausible and Simple Analytics use UTC+8.
The original protocol incorrectly said that all three shared that zone.
Baidu's reporting zone was never disclosed. Keep the three named
properties and rule unchanged. Use all adjacent months with positive counts on every
date in both calendars. Xuanwo uses Plausible, CUGER uses Baidu Tongji
and GiWiFi uses Simple Analytics. Check monthly totals and calendar
lengths. Never bridge a gap. Report counts below the threshold, median,
P90 and maximum by property, with a combined row for context. Ties at
1.8× miss. Repeated months are dependent. These are known properties
and the observations are already public, so the comparison cannot
establish how accurately the product handles a new URL. Do not promote
the experiment to the default based on this comparison.

## Results

The [rule](https://github.com/MounasCat/traffic-watch/commit/cefbbfba5ce6ecd1b99e2e0ffdf2446ecb6e5583)
and [time zone correction](https://github.com/MounasCat/traffic-watch/commit/a38983fa409424930eafbd950ec77028aac7e355)
preceded the cross-provider calculation. Each cell with two values
shows the original weekday prediction first, then the experiment.
Errors are ratios of the larger to the smaller value. Median and P90
use interpolation on the log scale.

| Umami sample | Hosts | Pairs | Below 1.8× | Median | P90 | Worst |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 44 | 206 | 167 → 169 | 1.260 → 1.262 | 2.088 → 2.073 | 8.233 |
| Earlier panels | 30 | 159 | 126 → 128 | 1.268 → 1.269 | 2.140 | 8.233 |
| V36 primary | 14 | 47 | 41 → 41 | 1.218 | 1.981 | 5.397 |
| Visible ICP number | 7 | 43 | 31 → 32 | 1.3149 → 1.3145 | 2.427 | 3.518 |
| Under 1,000 prior PV | 27 | 78 | 63 → 64 | 1.276 | 2.182 → 2.174 | 7.894 |
| Incompatible scenarios | 20 | 29 | 18 → 18 | 1.697 | 3.425 | 8.233 |
| Compatible scenarios | 43 | 177 | 149 → 151 | 1.226 → 1.235 | 2.023 → 2.012 | 5.397 |

The [replay](../traffic_watch/week_replay.py) combines the earlier
Umami panels with their exact-host backfills and the 16 primary V36
hosts. It excludes host groups, supplementary V36 controls and the
V35 English-language control. Two V36 hosts lacked adjacent full
calendars. The seven ICP labels describe homepages. They do not verify
where the readers are based. Subgroups overlap. Counts by month give more
weight to sites with longer histories.

The alternative changed 18 of 206 predictions. Only blog.lemonstar.me
in March 2026 and teek.seasir.top in January 2026 crossed the threshold
in the favorable direction. No other result changed sides. Median error
rose slightly. In the V36 group with compatible scenarios, the original
rule hit 35 of 40. With incompatible scenarios it hit 6 of 7. A warning
about potential variation is appropriate. Rejecting every volatile
series would have discarded many accurate estimates.

| Separate provider | Pairs | Below 1.8× | Median | P90 | Worst |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Plausible](plausible-months.md) | 11 | 7 → 7 | 1.236 | 3.268 | 6.296 |
| [Baidu Tongji](cuger-months.md) | 6 | 6 → 6 | 1.097 → 1.098 | 1.569 → 1.377 | 1.603 |
| [Simple Analytics](v36-validation.md#other-publishers-and-historical-counters) | 6 | 5 → 5 | 1.192 → 1.205 | 1.552 | 1.885 |
| All three properties | 23 | 18 → 18 | 1.208 | 2.419 | 6.296 |

Only four control estimates changed. There was no increase in hits.
GiWiFi has six pairs where both months were positive every day.
The earlier nine-month check required complete activity only in the
target month. The two denominators answer different questions.

## Reproduce

Run from a checkout containing the post-release checks. The first command
verifies the offline results. The second looks for a published previous
month from a URL without querying the target month. It may fall back to
site structure or decline if the live evidence changes.

~~~sh
python -m traffic_watch.week_replay --check
python -m traffic_watch.sitemap_month macin.org --forecast-only
~~~

## 中文说明

当网址能自动找到完整的上月公开计数时，命令行会多显示 `weekCheck`。
它把最近四周各自重复到下个月，按实际月份长度对齐星期。
`weeklyScenarios` 从早到晚列出四种假设下的总浏览量。
`compatibleEstimate` 是与原估值最近、对四种假设都严格低于 1.8 倍误差的整数。
如果不存在这样的整数就显示 `null`。假设范围不保证覆盖下月实测。
原来的 `estimate`、上下界和请求次数保持不变。上月记录不完整时跳过这项检查。

[逐项复算](../data/studies/v36-check/week-results.json)以 44 个精确主机的 206 组相邻完整月份为准，
每组两个月都必须逐日有正数，日值合计与月报相符。它们来自已归档计数，
不增加站点或月报数量，也没有测试任意网址能否找到历史计数。
其中 7 个站的首页展示 ICP 号，共 43 组。按星期加权有 31 组达标，试算有 32 组达标。
上月不足一千 PV 的 78 组则从 63 组增至 64 组。这两个子集有重叠。

总体从 167 组达标增至 169 组，但中位误差从 1.260 倍微升到 1.262 倍。
两个新增命中都来自较早的开发样本。V36 的 14 个可配对站仍为 41/47。
三份其他平台的公开报表也仍为 18/23。百度统计报表没有披露时区。
因此保留原估值，将四周试算单列。原四站网址流程盲测成绩不变。
