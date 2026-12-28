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

## Query-free comparison

The [narrow correction](https://github.com/MounasCat/traffic-watch/commit/cb351341ea7675e76684eccee584ee96801b9d8f) preserves every other exclusion. It recognizes the single query-only pattern above for literal same-origin paths. An address with a query, encoded delimiter, dot segment or foreign origin does not qualify. The archived homepage hashes match the discovery pages. Both maps are plain `/sitemap.xml` files. The forecast formula is unchanged.

| Repeated host | V37 formula | V38 cadence | V40 activity | Timing |
| --- | ---: | ---: | ---: | --- |
| underestimated.cn | 3,814 | 2,957 | 2,677 | Before viewing the linked summary |
| www.gnix807.cn | 926 | 1,006 | 1,166 | After finding a weekly chart, unscored |

[New captures](../data/studies/cold-lock-16.json) · [Activity points](../data/studies/cold-activity-16.json). This comparison tests coverage only. Neither point replaces its original abstention.

## Batch 17 before reading the site statistics page

The homepage of www.fuuuy.cn includes a filing declaration and links to a page titled 网站统计, or site statistics. Its HTML changed between discovery and estimation. The [locked snapshot](../data/studies/cold-lock-17.json) retains that link and gives a primary estimate of 2,916 and a cadence estimate of 3,879. The [activity estimate](../data/studies/cold-activity-17.json) is 3,601. Require a separate monthly PV count. A post calendar, article count or lifetime counter is insufficient.

## Batch 18 before reading statistics widgets

Two other blogs have public page widgets from a system that sometimes offers an annual figure and daily series. Neither captured homepage supplied an eligible monthly report. Use only navigation and page indexes provided by those publishers. No private dashboards, guessed report paths, user logs, or comment details.

| Host | V37 primary | V38 cadence | V40 activity | Public navigation |
| --- | ---: | ---: | ---: | --- |
| bearstaryellowbear.cn | 622 | 750 | 669 | About page. The publisher's sitemap also lists `/pulse`. |
| www.lanzlz.cn | 1,206 | 973 | 1,103 | About page. |

[Locked inputs](../data/studies/cold-lock-18.json) · [Activity comparison](../data/studies/cold-activity-18.json)

Both estimation snapshots contain visible filing text. The earlier navigation screen did not flag the second site. Keep the original screening count and the two later observations separate.

## A separate public-cloud lead

An independent search of [Chinese navigation settings](https://github.com/kmh1145/Firefly/blob/1bd9fa19b29be1354d46348ab03f96222c09517d/src/config/navBarConfig.ts#L107-L113) identified congyu.de. The live homepage has two identical public Umami links and a tracker on the same service. The footer displays a Guangdong filing string linked to the ministry. We have not verified the filing or whether it applies to this domain. This is a Chinese-language control with a `.de` suffix. Do not assume a mainland registration from the footer.

Before opening any report, the [primary point](../data/studies/cold-lock-19.json) is **947 PV** for November 2026, cadence is 841 and [activity](../data/studies/cold-activity-19.json) is 919. Require the same public-link authorization, exact hostname, matched tracker, Asia/Shanghai dates, monthly PV and independent daily reconciliation as the other sites. This observation is for reference only. Do not use it as training data, fold it into the old 45 sites, or treat it as an owner report.

## Checking another hostname on the same installation

After observing 12 recorded pageviews on just 10 dates for congyu.de, we followed up on a potential scope issue. The homepage declares zrblog.top as its canonical host. Its Open Graph URL, both feed links and the child URL in its sitemap index also name zrblog.top. The original estimator did not follow that foreign sitemap. We collected zrblog.top as a **separate** URL. Both public homepages include the same two dashboard links and the same tracker. The two map indexes are byte-identical. Keep these sites together for all independence checks.

Before any report filtered to this second host, the [primary estimate](../data/studies/cold-lock-20.json) for zrblog.top is **652 PV**, cadence is 564 and [activity](../data/studies/cold-activity-20.json) is 631. The discovery used a related outcome, so no independent blind-test credit is possible. Check only aggregate figures publicly shared by the publisher. If the single registered domain differs, describe the exact-host filter as a supplementary breakdown of that public property. Require explicit links and a matching installation on both homepages. Use a fresh dashboard session. Never use a project-wide total, pool the two hostnames or convert a missing date to zero.

发现第一个主机的首选网址指向另一个主机，两个首页明确关联同一公开计数器。另开一次网址采集，单独锁定第二个主机的估值。按主机分别查公开汇总，两个结果没有独立性，不能算作两个新的盲测站。
