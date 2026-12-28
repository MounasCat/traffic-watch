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

## Findings after the seven locks

[Offline evidence and request scopes](../data/studies/cold-directory.json) · [Verification code](../traffic_watch/cold_directory.py)

Across the six directory leads and two additional hostnames, six of eight initial locks contain estimates. Those six homepages displayed ICP-style text. No filing was verified against the registry. Two earlier abstentions later yielded estimates after the query-rule change. Both remain abstentions in the initial count. **No site qualified for the private owner trial.**

| First lock | Host | What the public pages established |
| --- | --- | --- |
| [14](https://github.com/MounasCat/traffic-watch/commit/17e1a6dc3614e1872fe8eac73bfad254fb17dde8) | loneapex.cn | The dashboard's robots policy returned HTTP 503 on three occasions. We stopped before reading a report. |
| 14 | www.gnix807.cn | Weekly chart only. The [16 retry](https://github.com/MounasCat/traffic-watch/commit/40109a689c2dc7bca96fefc18599110ca3d52627) followed this review. |
| [15](https://github.com/MounasCat/traffic-watch/commit/bf36766957a9f2f6029acebe71291811dea5927d) | underestimated.cn | The linked page showed a rolling 30-day label and publication counts. No November PV series. |
| [17](https://github.com/MounasCat/traffic-watch/commit/061ab8b2d3e5c1807874f3d2a39729f85fb586f3) | www.fuuuy.cn | Cumulative counters, visitor labels and article inventory. No exact November PV total. |
| [18](https://github.com/MounasCat/traffic-watch/commit/abe3580e99b8955de69f75ebc2e41a7ebbc9b08b) | bearstaryellowbear.cn and www.lanzlz.cn | The navigation and accepted HTML showed no usable calendar-month PV report. |
| [19](https://github.com/MounasCat/traffic-watch/commit/c66e6414194ab1867b5ce278a6293f5440a1775c) | congyu.de | Sparse public property. The visible canonical URL names the next host. |
| [20](https://github.com/MounasCat/traffic-watch/commit/9b094aacb579862d04b10ae3b24bdb3e5e3dbc0a) | zrblog.top | Related hostname selected after seeing the first report. |

We screened 227 public addresses. After removing overlaps with previous screens and the released catalog, 222 remained, 112 yielded a readable homepage and 74 of these showed an initial filing hint. This was a targeted search for public reports. It does not expand the original candidate pool. A changed filing hint on a later homepage is kept separately.

### One property, two host filters

Each row below uses one independent request for aggregate pageviews and a different request for daily observations. Both requests filter only on the exact host across tracked paths from November 1 through 30, 2026 in Asia/Shanghai. The publisher's Umami property lists congyu.de. It records both hostnames. We did not pool them, reconstruct absent dates, or use the results to calibrate the model.

| Host | Primary PV | Recorded monthly PV | Sum of returned days | Dates present | Dates absent | Overestimate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| congyu.de | 947 | 12 | 12 | 10 | 20 | 78.92× |
| zrblog.top | 652 | 33 | 33 | 19 | 11 | 19.76× |

Both observed totals fell below all three lower endpoints. Agreement between the sums does not establish that tracking ran on missing dates. These are tracked counts, with no independent confirmation of complete coverage. Both controls are excluded from the 45-site benchmark and the 177 owner candidates.

Run `python -m traffic_watch.cold_directory` to check the archived forecasts, timing, per-host query bounds and day sums. The optional `--cache` replays homepage and map evidence against locally retained files named by SHA-256. The manifest contains request fingerprints and aggregate observations. It omits share URLs, tracker identifiers, authorization material and raw replies. Offline checks cannot independently authenticate a publisher's service.

### What changed in the source client

For the literal `Disallow: /*?*` pattern only, plain paths on the same HTTPS origin can proceed when every other rule permits them. An offline check of 604 earlier robots files with HTTP 200 receipts and content hashes changed root decisions from 304 to 305 allowed among 323 auditable catalog hosts, and from 246 to 247 among 281 other hosts. The two targeted retries are separate. These are historical access decisions. They measure neither prediction accuracy nor current permission.

The updated command-line client flags a single explicit canonical HTTPS homepage on a different host with `canonicalHostMismatch`. It does not contact or export that destination. The estimate and the submission's exact-host scope stay unchanged. A canonical URL alone cannot establish shared readership. Both client changes are available on `main` after V40. The original release files and online checker remain frozen.

## 中文结果

本轮先查中文博客目录，去掉既有名单和先前筛选记录后剩余 222 个网址，112 个可读首页中有 74 个初筛备案标记。选出 6 个有公开报表线索的站，另查 2 个共用统计服务的主机。8 个主机首次锁定 6 个估值、2 个拒估。后续复查取回两个估值，其中一例已经看过图表。首次结果保留不变。**没有新增合格的非公开站长盲测样本。** 站点页脚声明尚未向工信部核实。

- `loneapex.cn` 的报表服务三次无法提供抓取规则，停止访问。另五站只有周图、滚动 30 天、累计量、发文量，或缺少可核对的日历月报。
- 同一个计数器按主机分别查 2026 年 11 月公开汇总。`congyu.de` 记录 12 PV，返回 10 个日期，主估值 947，高估 78.92 倍。`zrblog.top` 记录 33 PV，返回 19 个日期，主估值 652，高估 19.76 倍。两次日表求和均与各自月表相符。另有 20 天、11 天没有返回，无法区分无人访问和统计中断。第二个主机由第一个结果引出，不能独立计分。
- 新命令行工具会提示首页规范网址指向另一个主机。它只读取原页面，不访问或输出对方地址，估值不变。查询参数规则的修正另在 604 份旧规则上复核，根路径可访问判定从 550 个升至 552 个。此项只说明可读范围变化。两项改动已加入 V40 后续源码，原发布包和线上离线核对页保持原样。
