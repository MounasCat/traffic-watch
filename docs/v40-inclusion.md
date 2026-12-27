# V40 · Can a working counter have empty days?

[中文](#小站为什么会漏掉) · [Original study](v37-protocol.md) · [Cross-month check](v40-validation.md)

**Yes.** The historical panel requires positive traffic on every date, as well as a matching monthly total. Suppose a small site receives 60 pageviews in a 30-day month and every view independently lands on a uniformly random date. Even with a perfect counter, the probability of passing the positive-day rule is only **0.5984%**. Averaging two views per day does not ensure even one view every day.

## An offline sensitivity check

Keep the number of pageviews fixed. Assign each view to one of 30 dates independently. In the second scenario, use each historical site's November 2026 daily shares as the chances of choosing each date. Compute one probability per host and report the median over all 45. For example, a day with 20 of a site's 200 pageviews gets a weight of 0.10 throughout that site's scenario.

| Hypothetical monthly PV | Equal chances | Median for the 45 daily profiles |
| ---: | ---: | ---: |
| 60 | 0.5984% | 0.0183% |
| 90 | 20.64% | 1.91% |
| 120 | 58.49% | 12.12% |
| 150 | 82.78% | 26.77% |
| 200 | 96.64% | 51.63% |
| 300 | 99.89% | 84.48% |

These are conditional calculations. The 45 calendar shapes come from sites **already selected for positive days**. Their recorded shares also contain sampling noise. Sessions, automated requests, publication schedules, outages and changes in tracking can violate independence. These calculations cannot tell us how many small sites are missing or how a particular counter performed.

- Under equal chances, let `C(n,j)` count date sequences of length `n` that use exactly `j` dates. Start with `C(0,0) = 1`. Extend an existing sequence by reusing a date or adding a new one. This gives `C(n,j) = j C(n−1,j) + (31−j) C(n−1,j−1)`. Divide `C(n,30)` by `30ⁿ`.
- For varying shares, use independent Poisson counts with rates proportional to the shares. Set only the zero term of each probability array to zero. Convolve the arrays and divide the mass at `n` by the *unrestricted* probability of a total of `n`. Conditioning on the sum gives exactly the independent date choices above. This is a deterministic numerical calculation.

Run `python -m traffic_watch.cold_inclusion` from a checkout containing this supplement with the [development dependencies](../requirements-dev.txt). The [tests](../tests/test_cold_inclusion.py) independently check the full equal-chance curve by inclusion–exclusion and the unequal case at 30 and 31 views by direct counting.

## 小站为什么会漏掉

假设一个站 30 天合计有 120 次浏览，每次独立落在某一天。每天等可能时，30 天都能看到正数的概率是 58.49%。换用 45 个旧站各自的逐日浏览占比，算出的概率中位数只有 12.12%。内容发布、同一人连续翻页和统计中断都可能改变结果。这些概率只用于检验筛选规则的影响，不能当作国内小站入选率或某站的实际漏记率。

完整日历可以包含真正的零，但需要单独核实计数器覆盖。没有日期行、没有部署统计、网站确实零浏览是三种不同情况。保留站方原始零值，缺失不补零。后续若站主能确认整月持续统计，并且独立月报与所有日期相符，可单列含零日的核对组。既有 45 站的筛选口径和估值保持不变。
