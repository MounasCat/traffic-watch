# V36 · Additional checks on Chinese-language sites

[Published results](v36.md) · [Eligibility and scoring](v36-protocol.md)

[中文补测结果](#中文补测结果) · [November rows](../data/studies/v36-check/summary.json) · [Time check](#separate-check-on-earlier-months) · [Commands](#reproduce-the-follow-up)

**The local client now finds more public counters, but it still misses badly
on low-activity sites.** The November supplement yielded no complete positive
calendars. The four original end-to-end tests remain at 3/4 below 1.8×. These
additions to the source tree follow V36. Release assets and the live snapshot
are unchanged.

## November findings

Of 34 previously screened hosts, three had earlier archived months and three
were language controls. Among the other 28, only 19 had a positive total
that agreed with the days reported. All 19 had missing dates. Only five of
the 28 displayed an ICP number and only two of those five had usable reports.
An ICP label does not verify the location of a site's audience.

| Method on the same 19 reports | Returned | Below 1.8× | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Structure alone | 16 | 2/19 | 9.608× | 60.293× |
| Released URL discovery | 16 | 1/19 | 5.872× | 60.293× |
| Sparse recorded-count extension | 17 | 2/19 | 5.776× | 56.474× |
| Geometric blend | 17 | 2/19 | 5.970× | 56.474× |
| Accept display preferences | 17 | 3/19 | 5.776× | 56.474× |
| Repaired discovery, site estimate only | 16 | 4/19 | 4.026× | 60.293× |
| Repaired discovery, use a recorded-count scenario when available | 17 | 5/19 | 2.638× | 56.474× |
| Experimental four-week median on the preceding row | 17 | 8/19 | 1.988× | 56.474× |

The comparison target is **recorded PV**. Actual whole-site volume is
unknown. Abstentions remain in the hit denominator. Quantiles use returned
points with interpolation in log space. The worst case in every row was a
prediction of 350 against one view on one reported day. Requiring activity in
both boundary weeks leaves 15 reports. Even then the repaired recorded-count
comparison hits only 5/15 with a median of 2.074× on 13 returned points.

The repairs were developed after seeing these outcomes. On blog.qwqsky.top
the original estimate was 2,704. A linked page showed two dashboards. We
now check for a unique page-level link, a card repeating that exact link,
the same tracker on both pages and the correct registered hostname. This
recovered an October-based estimate of 123 against 151 recorded across 27
November dates. A reviewed deferred loader recovered blog.wanshushan.top,
giving 215 against 143 across 20 dates. The client never executes these
scripts or searches for dashboard IDs. Historical data from a retired share
on cloaks.cn remain separate from the [replacement link](https://github.com/yiiewang/yiiewang.github.io/commit/560b465cffdabd172c26a8bf0c8020ba3bfc545f).

Only two of 24 additional leads reconciled to positive November totals.
On blog.wei.qzz.io the structural estimate was 305, the counter projection
was 34 and the report showed 13 across five dates. On blog.furry.ist the
prior-based estimate of 147 missed 372 on 28 dates. The simpler structural
estimate was 455. Both remain outside the 19-site comparison.

## What the local client returns

- Regular mode requires a reconciled positive count every day to return
  `pageviews` from a newly discovered counter. It can also disclose an
  incomplete report as `incompleteMonth` or a standalone `reported-only`
  record with `recordedPageviews`, `reportedDays`, `positiveDays` and
  `missingDays`. An empty response supplies no observation.
- `--forecast-only` skips target lookups and target network requests. If
  sparse prior dates span the month but cannot support weekday estimates,
  `recordedCounter` may show a separate `recordedProjection`. When structure
  also fails this scenario may appear alone as `recorded-only`. It has no
  site estimate, measured PV or confidence limits.
- The geometric blend and weekly alternative are diagnostics only. The
  weekly alternative increased median error from 1.225× to 1.313× on the
  original 16 complete outcomes.

## 中文补测结果

本次补充只改动 V36 发布后的源码和研究材料。原有四站网址流程盲测仍是三站达标。
新增核查的 34 个历史候选和 24 条补充线索，都没有符合逐日正值标准的 11 月月报。

34 个候选中排除 3 个已有历史记录的站和 3 个语言对照，剩下 28 个候选，
其中 19 个站的日值能与公开月总数对上，但全部缺日。首页展示 ICP 号的 5 站里只有
2 站有这样的月报。下表比较的是**工具已记录的总量**，无法确认真实全站流量。

| 19 个缺日站的对照 | 返回点数 | 严格小于 1.8 倍 | 中位误差 | P90 |
| --- | ---: | ---: | ---: | ---: |
| 只看网页结构 | 16 | 2/19 | 9.608 倍 | 60.293 倍 |
| 原版自动识别 | 16 | 1/19 | 5.872 倍 | 60.293 倍 |
| 修复后只看全站估计字段 | 16 | 4/19 | 4.026 倍 | 60.293 倍 |
| 修复后有稀疏记录时改比计数器推算 | 17 | 5/19 | 2.638 倍 | 56.474 倍 |
| 再用四周中位数作开发实验 | 17 | 8/19 | 1.988 倍 | 56.474 倍 |

分母包括拒答，中位数和 P90 只用实际返回的数值。看过结果后修正的统计页识别，
使 blog.qwqsky.top 的预测由 2,704 变成 123，月报为 27 个日期合计 151。
最极端的是仅一天记录到 1 PV 的站，网页结构给出 350。无法据此断言全月只有一次浏览。

普通查询会把缺日或含零日报表放在 `incompleteMonth`，或单列为 `reported-only`。
`recordedPageviews` 只表示已记录的总数。预测模式跳过当月数据，前月过于稀疏时可另列
`recordedProjection`，不会覆盖全站中心估计 `estimate`。结构推算会提示低活跃站容易被高估。

[查看 8 月与 9 月的跨月核验](#july-only-results-and-a-restricted-september-check) · [查看中文校园 Wiki 的历史月报](#other-publishers-and-historical-counters)

## Registration before opening November data

These are **additional** cases collected after the V36 release. Keep the original
16 sites, their scores and the four pre-registered discovery comparisons unchanged.
A website publishing its own analytics makes verification easier. The resulting
sample cannot be generalized to arbitrary websites. Visible ICP text is only a
homepage label.

[Batch 01](../data/studies/v36-check/batch-01.json) includes eight leads. Six
homepages linked to an analytics page, two project repositories advertised a
public dashboard that could not be bound automatically to the current deployment.
One of those, blog.amamo.top, was already a rejected candidate. Count no site
twice. www.jiahim.com is a failed alternate entry for jiahim.com. Do not score
it as a second site.

- The first live result used the released forecast-only function and public
  requests subject to the site's robots rules. DNS failures stay missing in
  the live test. For the separate static replay, retain the exact homepage
  hash and a valid same-host sitemap when available. Retry public documents
  over plain HTTPS through the normal environment proxy. No substitute host
  or analytics totals are used as features.
- The detector under test accepts only a reviewed static Firefly / Aemeath
  loader, an explicit same-host analytics anchor and an outbound share in the
  ready dashboard. Require the same installation on both pages, an identical
  tracker and an exact registered hostname from the public counter. Do not
  execute scripts, derive a share link from an ID or request restricted data.
- Keep the existing October weekday rule and partial-calendar requirements.
  Without a valid prior, fall back to the locked capacity prediction. An
  empty calendar is missing evidence, never a zero label. Three counters
  have matching metadata and empty October calendars. One provider excludes
  automated reading. Four leads have no eligible automatic path.
- Only an independently reconciled November 2026 report for one exact host in
  Asia/Shanghai qualifies. Match all 30 strictly positive daily PV bins to the
  monthly total. Retain missing results and disclose how many attempts yielded
  labels. Include every eligible host in the hit denominator, including sites
  where a method abstains. Report the live and replay paths separately. Apply
  the strict comparison `10 × larger < 18 × smaller` before rounding.

## 中文说明

这是 V36 发布后新增的核验。首批八条线索中，三站的公开报表与安装标识、主机相符，
但均无合格的十月数据。先锁定结构预测，再查询十一月。首轮联网失败和后续成功取得
公开网页的结果分开保留。只有逐日正值与整月汇总完全一致的精确主机才能计分。
候选、未核实月份和已核实站点分别计数。原版 16 站和其中 4 站的自动流程盲测结果不变。

## Incomplete calendars

None of the three readable counters in Batch 01 returned daily bins for
November. The monthly aggregate was zero in each case. None is a verified zero.
The eight leads contribute no scoreable case.

[Batch 02](../data/studies/v36-check/batch-02.json) preserves four further
attempts. A root that redirects its robots file (liyueovo.top) is kept outside
the named subdomain. Do not follow the HTTP-only disclosure from a different
origin for blog.bbcslook.top. Respect robots exclusions on the two self-hosted
dashboards. The phrase "prioritized" means that the dedicated analytics page
would take priority over an About page. This change alone does not authorize
retrieval or verify any data.

For blog.wei.qzz.io the V36 CLI used five reported October dates adding up to
the published total of 35, too few to extrapolate individual weekdays. Its
pre-recorded fallback is **305**. Before opening November, separately lock a
test of **34** for the recorded counter, scaled from 35 × 30 / 31. This
alternative concerns the counter only. It makes no guarantee that tracking
was continuous.

[An additional diagnostic panel](../data/studies/v36-check/gapped-lock.json)
contains all 34 previously screened Umami candidates from two earlier searches
where the November screen flagged low counts or missing/mismatched observations.
This is **not a blind sample**. Three hosts with earlier published months and
three language controls remain separate. Preserve abstentions, no-map cases,
opt-outs and failures. No new model training. Use the same V36 release code
for structure and automatic discovery. A manually confirmed disclosure may be
shown separately. It cannot count as a successful automatic discovery.

For both groups, before reviewing these totals, fix the following rules.

1. Keep the primary test unchanged. A second analysis can compare a *recorded*
   counter when the exact full-month total is a positive integer, daily dates
   are unique and in range, all daily values are non-negative integers, and the
   sum equals that total. Report the number of observed dates. Missing dates
   remain unknown, never imputed as zero. Retain empty and inconsistent
   calendars as unscored. Do not add any gapped records to the primary archive.
2. Apply the October weekday rule first. If its evidence checks fail, try the
   following diagnostic only for that secondary question. Scale the reconciled
   October recorded total by 30 / 31, rounding to the nearest integer with a
   minimum of one. Require three or more positive dates, at least one in October
   1–7 and one in October 25–31, and at least 21 elapsed days between the first
   and last. Otherwise keep the released forecast or abstention. Keep manual
   and URL-only forecasts apart. Do not use November counts to select methods.
3. Show coverage, errors, strict hit rates and failures. In a further subset
   check, require activity in the first and last weeks of the outcome month
   as well. It is a description of availability, never a forecasting input.

十月只有零散日值时，比较的是站主统计工具实际记录的整月总数。
有三天以上正值、月初月末都有记录、首末活动间隔至少 21 天才试算。
十一月缺日、埋点中断或总量不符不能等同于全站完整实测。
34 个历史候选此前已按可用性筛查，只用于诊断。不得并入新站盲测。

## Dedicated links and alternate origins

[Batch 03](../data/studies/v36-check/batch-03.json) preserves eight more
attempts. Count only blog.furry.ist as having an eligible linked counter.
It reported 100 PV across 24 October dates. The unchanged prior-only command
produced **147**, compared with **455** using the structural rule. A simple
days-per-month ratio gives **97** as a diagnostic only. The registered
weekday method has priority. Keep the same two evaluation definitions.

One other shared dashboard registered a different host. Five providers were
unavailable or excluded automation. The last project page could not be
reached by the released discovery rule. Retain these as unverified inputs.

第 3 批的 8 站中，只有 blog.furry.ist 的统计来源通过核对。
原版程序自动识别 10 月的 24 个日值并预测 147 PV。
无上月信号时的 455 PV 和按月长折算的 97 PV 单独保留作对照。

## Forecasts fixed for the 34 screened candidates

[The October-only decisions](../data/studies/v36-check/gapped-priors.json)
preserve a forecast or an explicit missing value per method, including the
automatic and analyst-supplied paths. All trials use the locked structural
model. Of 34 sites, 3 have complete October calendars, 8 support a partial
weekday estimate, 6 have some reconciled October activity but insufficient
weekday support and 8 have an empty October response. Six were subject to
robots exclusions and three only had restricted or nofollow source links.
Two complete October records already existed in the public archive. Use a
fresh exact-host binding for any November recheck, including those two.
Skip any disallowed or inaccessible request and preserve its status.

The first three methods in [the comparison](../traffic_watch/recorded_prior.py)
are structure alone, the released prior rule on archived URLs and the addition
of the predeclared sparse recorded-volume check. As an additional diagnostic
after the Batch 03 outcome, test equal weights in log space between the
structural estimate and a supported partial-weekday estimate if at least seven
October dates are absent and both ends of the month meet the activity checks.
When either forecast is missing or the month has fewer gaps, keep the preceding
method. Do not treat Batch 03 as validation of this blend.

A further parser check accepts a public link containing just the dashboard
display settings for date range (30 days or 12 months), first page or theme.
Reject duplicate parameters, filters and unrecognized settings. Discard the
display settings before constructing any calendar request. Two homepages
contain such links. One has no October observations. This extra route is
recorded separately from the original URL path.

34 站预测中的自动流程只用存档首页能找到的公开统计。手工提供的面板另列，
缺失仍为空。另测两项改动，一项比较稀疏日期下的结构与上月信号组合，
一项仅识别报表链接的显示参数。未核实的月份不进入计算。

## Additional language and discovery controls

Keep [Batch 04](../data/studies/v36-check/batch-04.json) separate from the
primary Chinese-language and visible-ICP comparisons. One candidate was
already in the unlabelled snapshot, a researcher's personal homepage linked
to a counter with a different installation ID, and a December integration
did not produce a verified October route. Do not reach beyond those links.

The remaining site, vitaceae.github.io, is a Traditional Chinese language
control with no evidence of mainland registration. It is not an independent
mainland test. A sparse page receives the unadjusted structural group center
of **8,042**. Six reported October dates reconcile to **6**. The already
specified sparse counter calculation gives **6** for November. Keep the
complete and incomplete calendar tests separate, including failed checks.

第 4 批仅作补充对照。繁体中文站的十月合计为 6 PV，有六个日值。
旧模型在这一类首页只能返回组中心 8,042。按已固定的稀疏规则试算为 6。
其他站点未能核对同一安装标识或没有合格的发现路径。

## Separate check on earlier months

[November receipts](../data/studies/v36-check/reported-november.json) have
now been opened. Of 34 screened cases, 22 reconcile to a positive count, two
are empty and ten have no permitted or accessible read. Of 24 additional
leads, two reconcile to positive counts. Every one of those 24 positive
monthly totals has missing daily observations. None qualifies for the
complete-calendar evaluation or an expansion of the 16-site test.

For a separate time check, fix **July → August 2026** before retrieving
either period. Use exactly the 29 cases in the November receipts with
a successful exact-host check on cloud.umami.is (23 screened and six
additional). Include the controls and empty calendars. Check the same
public share, installation, region and host again. Keep failures. No
private dashboards, new URLs or future page characteristics are inputs.
A new observation month does not make these new websites. They were
selected based on availability in *later* months. No model is fit here.

* Predict 31 August dates from July only. The reference is the positive
  July total. The weekday estimate uses July 4–31 in full weeks with
  weights 1, 1, 2, 4 in order. As in the release, require two or more
  reported bins per weekday, a positive final week and at least seven
  positive days in the final 28. Ignore absent days, include explicit
  zeroes, and round to the nearest integer with ties to even.
* The extension uses the same weekday forecast when available. Otherwise
  allow the July total only when the sparse activity requirements above
  hold (both months have 31 days). This alternative estimates **recorded
  PV**. A lack of usable prior data is an abstention. No structural estimate
  from a December page is substituted in this test. Lock each July result
  before accessing August aggregates.
* Report complete and gapped outcomes separately, with all outcomes
  counted in the relevant denominator and error factors for returned
  points only. A positive total must agree with all reported daily bins.
  Maintain a second breakdown for automatically linked counters. This
  checks the temporal rule conditional on verifying the counter. It cannot
  measure new-site discovery in July.

另做一次时间外推核验。固定 11 月能在 Umami 官方云上核实同一主机的
29 个候选，先锁定 7 月数据生成的预测，再查 8 月。不用 12 月的首页结构补值。
这些站点由较晚月份的可核查性筛出，不能称为陌生站独立盲测。
将整月每天均有正数的报告与缺日或含零日的记录分开评分。

### One additional comparison before opening August

During July collection, a diagnostic using the already opened October and
November records suggested a possible improvement for partial priors. Keep
every method above, and additionally evaluate `typicalWeek`. Require a usable
weekday or sparse estimate, an incomplete prior and a positive recorded total
in each of the final four non-overlapping seven-day blocks. Multiply the
median of those four sums by the number of days in the next month divided
by seven. Round ties to even. Keep the extension unchanged otherwise. Fix
this comparison in the same July-only file. Do not use it to choose which
sites or months to score. It cannot recover counts for missing dates.

The automatic subgroup includes the 15 eligible released paths from the
screened group and the three released paths from Batches 02–04. Preserve
the newly decoded links only in the separate November replay.

另在查询 8 月前增加一项对照。前期记录不全、已有可用推算且最后四周每周都有正数时，
取四个周合计的中位数乘以下月天数再除以七。该方法源自已看过的 11 月记录，
11 月结果只用于开发。自动发现子组固定为原版能识别的 18 站。

### July-only results and a restricted September check

The [July predictions](https://github.com/MounasCat/traffic-watch/commit/7cb5beab6bb072ccef1a032d65d178a35db365b7)
were committed before querying August. All 29 counters were checked.
[Seventeen August reports](../data/studies/v36-check/reported-august.json)
contained PV. Twelve were empty. Of the 17, only [blog.qwqsky.top](https://blog.qwqsky.top/site/census/)
reported positive values on all 31 days. These summed to **162 PV**.
The July-only weekday prediction was 120, an error of 1.35×. The publishing
link required the later discovery repair. It is outside the original automatic
subgroup. No claim about arbitrary new URLs follows from this one complete
historical month.

| [August check](../data/studies/v36-check/timing.json) | Returned | Below 1.8× | Median | Worst |
| --- | ---: | ---: | ---: | ---: |
| Repeat any positive July total | 12 | 7/17 | 1.783× | 4.037× |
| Weekday | 6 | 3/17 | 2.300× | 4.800× |
| Weekday with sparse option | 10 | 5/17 | 1.996× | 4.800× |
| Weekly median option | 10 | 5/17 | 1.775× | 3.739× |

These rows mix 16 gapped reports and one complete outcome. For the 16
gapped ones alone, the weekly option hit 4/16, median 1.983× across nine
returns. In the original automatic subgroup there were 13 positive reports,
all gapped. Both the extension and weekly option returned eight predictions
and hit 3/13. Their medians were 2.619× and 2.295×. A median under 1.8×
across selected returns does not establish a 1.8× guarantee.

As a final historical check, exclude **all 12** hosts with any September
availability label in the earlier screens. Use all other 17 already bound
Cloud hosts. Freeze the [August-only projections](../data/studies/v36-check/august-lock.json)
before requesting September counts. Apply the same four methods with 30
target dates and a 30/31 length adjustment on volume projections. Keep
every empty report and abstention. No December structure or later PV is
an input. This subset still depends on non-random selection of the sites.

7 月推算 8 月时，29 站中有 12 站在 8 月没有记录，16 站缺日。唯一全月每天都有
正数的 blog.qwqsky.top 共 162 PV，已锁定的预测是 120，误差 1.35 倍。
原版网址流程无法发现该站的多面板统计页。有 17 站能核对正数月总数，
四周中位数法只返回 10 站，5 站达标。虽然返回值的中位误差为 1.775 倍，
原版可发现子组只有 3/13 达标，中位误差 2.295 倍，不能把整体宣传为达标。
再用 8 月推 9 月时，事先排除已有 9 月筛查记录的全部 12 站，剩余 17 站先锁预测再查月报。

### September results

[Seventeen August decisions](https://github.com/MounasCat/traffic-watch/commit/d876cc18cd272e7a06ed5e014492e76688c67583)
preceded the first September read for this check. Six responses were empty.
The other 11 had gaps. No August-to-September outcome reached the
complete-calendar standard. The original automatic subset had nine positive
reports. It produced the same five eligible forecasts as the full sample.

| [September check](../data/studies/v36-check/september.json) | Returned | Below 1.8× | Median | Worst |
| --- | ---: | ---: | ---: | ---: |
| Scale any positive August total by 30/31 | 9 | 2/11 | 3.250× | 13.000× |
| Weekday | 2 | 1/11 | 2.195× | 3.091× |
| Weekday with sparse option | 5 | 1/11 | 3.476× | 6.625× |
| Weekly median option | 5 | 2/11 | 2.714× | 6.625× |

There are [two newly verified positive daily calendars](../data/studies/v36-check/complete-counters.json)
across these follow-up files. In addition to the August outcome for
blog.qwqsky.top, yujingblog.top recorded **3,889 PV across all 31 days of
October**. The latter was already known as a prior when the time check
started. It supplies no new blind outcome. Both reports match exact
registered hosts, installed trackers and one calendar month in Asia/Shanghai.
A complete counter calendar still cannot rule out missing page tags or blockers.

9 月核验保留了提前锁定的全部 17 个候选。6 站空报，11 站缺日，星期模型加稀疏扩展
只命中 1/11，周中位数实验命中 2/11，均只返回五个点估计。
补测另核实了两个逐日为正的完整站月，分别为 blog.qwqsky.top 在 8 月的 162 PV
和 yujingblog.top 在 10 月的 3,889 PV。后者是 11 月预测已用过的前月数据，
不当成新的独立验证结果。记录完整也无法排除漏埋点或访问者拦截脚本。

## Other publishers and historical counters

[GiWiFi Wiki](https://github.com/gaoajia/GiWiFi-Wiki/commit/5c3dc71e01fc3b30278691e5f1f1b80199b463ce)
added the site-wide VuePress plugin and a link to its [Simple Analytics
dashboard](https://simpleanalytics.com/giwifi.iluoli.ren) on October 5, 2021.
The [published property](../data/studies/v36-check/giwifi.json) reports
**10,246 pageviews across 42 positive calendar months**. Its homepage did
not resolve in the new [URL test](https://github.com/MounasCat/traffic-watch/commit/44bfb98373436eae15fc46eea4136347e02c2978).
There is no November 2026 point or positive observation. The property could
have included aliases. Ad blocking, outages and deployment changes affect
coverage. It is a Chinese-language campus network guide, not an official
measure of the university's traffic.

Using the [public chart API](https://docs.simpleanalytics.com/api/stats),
we compared a monthly table with three consecutive daily tables from October
1, 2021 through November 30, 2026 in Asia/Shanghai. Both aggregations and
the independent re-read agree on dates, scope and PV. The date parameter
`end` is exclusive. We checked the actual response timestamps and discarded
only an extra **zero** bucket exactly on that exclusive boundary. The
provider includes request timings, so another response can have a different
byte digest. We retain the first response digests along with the dated
aggregates. Twenty all-zero months after March 2025 remain unscored.

| GiWiFi calendar group | Method | Returned | Below 1.8× | Median | Worst |
| --- | --- | ---: | ---: | ---: | ---: |
| Positive recording every day | Prior rate | 9 | 5/9 | 1.369× | 7.000× |
| Positive recording every day | Weekday | 9 | 6/9 | 1.277× | 4.948× |
| Any positive month | Prior rate | 41 | 11/42 | 2.667× | 10.273× |
| Any positive month | Weekday | 33 | 14/42 | 2.004× | 12.447× |
| Any positive month | Weekday plus sparse option | 36 | 14/42 | 2.136× | 12.447× |
| Any positive month | Weekly median option | 36 | 11/42 | 2.934× | 24.000× |

The [rolling results](../data/studies/v36-check/giwifi-results.json) use only
the immediately preceding month's observed dates and the next month's length.
This is one published chart, inspected before replay. The nine months are
part of the 42. The absence of a previous month counts against coverage.
The last 28 days supply the same 1, 1, 2, 4 weights. Chart zeroes enter the
weekday mean explicitly. Their presence cannot establish continuous tracking.

The Plausible link in the [HabitKids project](../data/studies/v36-check/owner-leads.json)
returned 404. The alternate WWW homepage had insufficient structure.
For 265832.xyz the canonical replay gave 1,744 after the earlier estimate
of 1,629. The [publisher's chart code](https://github.com/chfychin/chfychin.github.io/blob/786f6a9fa990b1990984fbd33b970da93bfd4988/js/census.js)
uses Baidu PV, but November had no numeric value in the earlier inspection.
A missing field rendered as a zero supplies no evidence. The October-only
total of 126 had no daily reconciliation. Neither domain enters the scores.

中文校园网络指南 GiWiFi Wiki 曾在全站启用 Simple Analytics。
核对北京时间 62 个月的日图和月图，42 个月有正数，合计 10,246 PV；
另外 20 个月全零，无法证明持续采集。首次联网时域名无法解析，保留拒答。
这份历史属性报表不代表学校官网流量。用紧邻上月预测下月，每天均为正的 9 个目标月
中有 6 个低于 1.8 倍，中位误差 1.277 倍。放宽到所有正数月后，
星期模型只返回 33 次，14/42 达标。所有月份来自同一站，不能按 42 个新站计算。
HabitKids 的统计链接返回 404。265832.xyz 的 11 月原始数据无有效数字，
不把图表显示的零当成真值。

Jekit also provides a public [statistics page](https://jekit.cn/stats/).
The [first attempt](https://github.com/MounasCat/traffic-watch/commit/05cb216fbea2d1cb98f34e75a035b3a951b5736f)
failed to resolve its homepage. A later static retry found one dated day and
18 pages. Its sparse-group fallback was 8,042, flagged for extrapolation.
The official SDK's historical report returned HTTP 403, so there is no
verified PV or error. An advertised dashboard is not sufficient evidence.

## Reproduce the follow-up

From the repository root with the Python dependencies installed, run

~~~sh
python -m traffic_watch.v36_validation --check
python -m traffic_watch.v36_timing --check
python -m traffic_watch.simple_history --check
python -m traffic_watch.small_current --check
python -m unittest discover -s tests -p 'test_v36*.py'
python -m unittest discover -s tests -p 'test_simple_history.py'
~~~

These offline commands verify the pinned forecasts, reconcile the preserved
calendar series and regenerate the scores. They can detect a change to an
input. They do not prove that a remote owner publishes the same numbers today.
The chart and time checks optionally accept `--cache PATH` for
original documents named by SHA-256. For the two fully reconciled months,
the latter also replays link discovery and checks the raw aggregate queries. The repository excludes dashboard contexts,
raw third-party HTML and visitor-level data. Webpage discovery in the
supplement is documented by a dated [replay](../data/studies/v36-check/replay.json),
which can be checked against the [frozen prior choices](../data/studies/v36-check/gapped-priors.json).
Re-running the same live request can fail or reach a changed page.

To inspect a current public URL with the CLI, compare these two calls

~~~sh
python -m traffic_watch.sitemap_month blog.qwqsky.top --forecast-only
python -m traffic_watch.sitemap_month blog.qwqsky.top
~~~

离线命令复算的是已存档的月总数、日序列和评分。重新联网时，站主可更换链接、关闭公开访问或
修正数据。Jekit 公开历史接口返回 403，保留首页重试得到的 8,042，缺少答案，不计分。
