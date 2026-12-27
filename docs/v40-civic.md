# V40 · A municipal portal outside the small-site sample

[中文](#中文) · [Prediction lock](https://github.com/MounasCat/traffic-watch/commit/a982b56414518ac3b1ac93fdd3e6032ea595f345) · [Source record](../data/studies/cold-civic-review-01.json)

**Source credit · 来源：深圳市应急管理局**

The Shenzhen Municipal Emergency Management Bureau publishes separate charts for pageviews and visitors. We found the [October announcement](https://yjgl.sz.gov.cn/zwgk/xxgkml/sjfb/sjcx/tab3/content/post_13048453.html) by title. The announcement dates the release. The number comes from the [official chart](https://yjgl.sz.gov.cn/zwgk/xxgkml/sjfb/sjcx/tab3/) under 门户网站访问量, using the series 网站浏览次数（万次）. The [terms](https://yjgl.sz.gov.cn/fzgn/bqbh/content/post_11467530.html) restrict commercial reuse. This is a noncommercial research reference. The code license does not extend to the quotation. Commercial deployments should exclude the reference and links unless separately authorized.

| October 2026 | PV | Ratio to the published figure |
| --- | ---: | ---: |
| Portal chart, shown in units of 10,000 | ≈131,000 | 13.1 in the chart |
| V37 and V38, 31-day comparison | 7,678 | ≈17.06× low |
| Other emergency management departments | 145,042 | ≈1.11× high |

We locked both calculations on 27 December 2026 at 19:51:10 UTC. The announcement and chart were read at 19:52:47 and 19:53:27 UTC. The trial reconstructed an earlier period. The public homepage contained an ICP declaration, but its December structure may differ from October. The sparse model returned the same group estimate for five training peers. Its November baseline was 7,430. We scaled it by 31 / 30. The second calculation applied the median 2025 annual rate across three other departments. Those three totals vary by a factor of about 940. One good result on a department cannot justify using its peer group for small independent sites.

We also checked 12 monthly notice pages from November 2025 to October 2026. They document publication by the same bureau. Only the October comparison was locked. The chart has 52 distinct consecutive months from July 2022 to October 2026. It contains no November 2026 row. Treat all these months as one publisher. The October figure is approximate. The bureau did not document rounding, the exact hostname filter, day boundary or tracking completeness in the chart. It cannot serve as an exact-domain observation or a private measurement. We distribute only the single research observation and its provenance, not a copy of the chart or series in the product snapshot.

Run `python -m traffic_watch.cold_civic` to verify the published aggregates, dates and predictions. Adding `--cache DIRECTORY` checks the exact original `2026-10.html` and `column.html` bytes and parses only the monthly pageview series. Source pages can change.

## 中文

**来源：深圳市应急管理局**。仅作非商业研究。原站的[版权保护条款](https://yjgl.sz.gov.cn/fzgn/bqbh/content/post_11467530.html)限制商业使用、商业性转载摘编及商业性网站链接。商业部署请剔除此项引用和相关链接，或另外取得授权。

先按标题找到月报入口并锁定两种算法，再打开公告和图表。公告标明发布时间，数字来自官网「门户网站访问量」中的「网站浏览次数（万次）」。2026 年 10 月图表为 13.1，折合约 13.1 万次。独立浏览人数为另一项指标。网页未说明实际舍入规则、主机筛选、统计日界或逐日明细。图表覆盖 2022 年 7 月至 2026 年 10 月，共 52 个月，未公布 11 月。另查验 2025 年 11 月至 2026 年 10 月的 12 份月度公告。均来自同一发布方，仅最后一期有预先锁定的估值。

通用估值经天数调整后为 7,678，约低估 17.06 倍。另按三个外地同类部门的年浏览量中位数折算，为 145,042，约高估 1.11 倍。两个数都在读取月报前锁定。部门网站与独立小站的读者来源不同，不能据此推断陌生小站的误差。此项对照不纳入 11 月主试验或产品统计库。
