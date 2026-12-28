# V40 · November checks from a Chinese blog directory

[中文口径](#中文口径) · [Original protocol](v37-protocol.md) · [Calendar and inclusion rules](v40-validation.md)

## Batch 14 before reading the reports

Discover public blog homepages via the December 18 [FriendLinks](https://links.needhelp.icu/) directory. Use only public navigation labels and matching installation evidence to choose report leads. No counters, directory popularity scores, registration data, or tracker identifiers enter the estimates. None of the following hosts appears in the released 564-host checker. These are public leads, separate from the 177 owner candidates.

| Host | V37 primary | V38 cadence | V40 activity | Evidence at prediction |
| --- | ---: | ---: | ---: | --- |
| loneapex.cn | 1,569 | 1,572 | 1,309 | Homepage filing text, tracker and public link. No map. |
| www.gnix807.cn | — | — | — | Public chart link. The URL collector abstained on a wildcard rule. |

[First estimates and all attempts](../data/studies/cold-lock-14.json) · [Activity comparison](../data/studies/cold-activity-14.json)

For loneapex.cn the first two attempts failed at DNS and HTTP 522. The next homepage had the same SHA-256 as the discovery page. The map redirected and did not contribute. For www.gnix807.cn the collector conservatively rejects the root on a wildcard pattern. Preserve the abstention. Do not count an incomplete marker as a confirmed filing. None of these sites has been verified with the official filing authority.

We will accept November 2026 pageviews on the exact host, all tracked paths, Asia/Shanghai, one independently requested monthly total and 30 dated daily numbers summing to it. A day with no pageviews is a separate sensitivity case. A public share must be explicitly linked and match the installed tracker. Do not follow administrative pages or read individual visit records. Keep failures in the log. A missing report says nothing about the site's traffic.

## 中文口径

从中文博客目录的公开链接查找站主主动展示的月报。先公开记录 2026 年 11 月的估值和拒估，再打开报表。首批一个网站首页有备案声明，主估值 1,569。另一个网站的采集器因保守解释通配规则而拒估。未向工信部核实登记。即使月表和日表相符，也只能计入公开来源对照。

## Batch 15 before reading the summary page

A third Chinese blog, underestimated.cn, links to a statistics summary and displays a filing declaration. The [unchanged collector abstained](../data/studies/cold-lock-15.json). Its [activity comparison](../data/studies/cold-activity-15.json) is also empty. We have not viewed the linked page.

Both this site and www.gnix807.cn have a `Disallow: /*?*` rule. The first collector stopped at the initial slash. This overestimates the scope of a rule requiring a literal question mark. The former site explicitly allows `/` and describes the rule as excluding URLs with parameters. Keep both original abstentions. Test a narrow correction separately on these same two hosts, using plain query-free HTTPS paths only. Keep every other exclusion and all scoring rules. Treat the www.gnix807.cn retry as unblinded because its public chart was already inspected. Record any new estimates before opening the third site's summary. Never count a retry as an additional site.
