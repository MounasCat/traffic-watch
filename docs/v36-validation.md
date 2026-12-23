# V36 · Additional checks on Chinese-language sites

[Published results](v36.md) · [Eligibility and scoring](v36-protocol.md)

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
