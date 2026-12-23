# V36 · URL-only evaluation protocol

## Freeze before looking at new counts

Use [the V35 archive](v35.md) for development, including the first seven previously unseen sites. Keep the earlier baselines and every earlier observation as published. Enforce the same November 2026 eligibility criteria and strict integer 1.8× hit rule as [V34](v34.md). Exclude known counters and aliases. Related domains, other languages, ranked sites, other months and other scopes belong in separate reports. Missing estimates stay in the eligible denominator. A missing or invalid sitemap is no reason to drop a case. Publicly commit forecasts before inspecting a new batch of outcomes.

Collect only the homepage, its optional same-host sitemap and provenance. A separate collector verifies monthly and daily completeness. Prefer explicit counter links published by a site owner. Never use PV, a ranking, a tracker ID, filing text or a host name as a regression feature. Score each point before rounding error factors, including any estimates displayed as ranges only.

## Development choices

- Two or more dated days or an archive link indicate a feed. An undated homepage with fewer than five internal paths uses the size-sensitive model. These thin homepages remain identifiable in the results. A single-page application with zero visible paths and just the root URL in its sitemap stays with undated tools, with a support warning. No training page had exactly this structure.
- When the log directory count is at most log(2), use the square root of content count minus homepage links, floored at one inside the square root. Use the reciprocal-translation-adjusted size when available. Cap effective directories by visible internal paths. This is a proxy for content beyond the home feed. Keep actual counts intact.
- Apply [the V34 robust fit and outer-fold intervals](v34.md) to 31 sites. Warn about absent maps or log features more than log(1.8) beyond their training range before imputation and clipping, for columns observed on at least three comparable sites. A warning changes neither the point nor the score.
- Compare the old and revised features on identical folds. In a second analysis, replay the seven V35 sites after fitting on the older 24 only. All 31 sites influenced model selection. This includes several alternate transformations of flat directories, counts of other page elements and navigation splits. Thresholds from four to eight internal paths made the same split here.

## Single-page tool check

[Playlist Out](https://github.com/LengxiQwQ/playlistout/tree/29c3f75e20c16e25368a8a04448c267f543fcce7/web) has an independent public counter in its own repository. Use the [source template of a November 29 build](https://github.com/LengxiQwQ/playlistout/actions/runs/46309284052) and the matching one-URL sitemap. The homepage digest refers to the build input. This is a **separate site-level UTC check**, outside the primary exact-host Asia/Shanghai counter protocol. The [locked forecast](../data/studies/playlist-lock.json) is 8,113 pageviews with an empirical range of 1,450–34,787. V34 gives 8,100 and V33 abstains. SHA-256 of the lock is `b3499b5f469c0b2287a0ea9012276e69c9f3a0771ab3424039231b8ec3613071`.

Subtract each public same-instant daily running count from the cumulative count to recover the count just before the UTC day began. Check repeated boundaries and difference consecutive boundaries. Require every daily increment to be positive and at least the reported intraday count. November is the primary month of this supplementary check. Report October separately if counter continuity can be verified. Any change in counter semantics must be disclosed. Do not infer that all included pageviews belong to one hostname.

## Commands

```sh
python -m traffic_watch.small_v36 --check
python -m traffic_watch.small_lock new-public-pages.json /path/to/sha256-files forecasts.json
```

The first command verifies the [development replay](../data/studies/small-v36.json). The second accepts the V34 public-page manifest plus optional `sourceKind=github-pages-source-template` and a pinned 40-character `commit` for this supplementary check. It refuses known counters, modified source bytes and an existing output file.

## 中文说明

先公开本轮完整预测，再揭示新样本实测。31 个开发站里包含上轮首次揭晓的 7 站。每次剔除整个目标站及其历史，评价新旧特征在同一批域名上的表现。未估算的站点保留在分母里。缺地图、特征超出训练范围只提示风险。单页工具站用 UTC 日界单列核对，源码模板与生产网页分开标注，不能并入北京时间精确主机检验。

## Second lock after cohorts 01–05

The [first V36 results](../data/studies/cn-followup-results.json) expose a failure on seven new sites. All seven use Astro. They are now development data. Keep the primary results above unchanged. Treat the separately registered www site as auxiliary. No same-site history, counter, hostname, popularity rank or ICP flag can enter the structural inputs.

Test a second rule alongside the first in all subsequent primary batches. Use `python -m traffic_watch.small_lock --revised manifest.json CACHE out.json`. The first V36 baseline remains the 31-site fit. The revised model gets 38 development sites, including only November for the latest seven. It uses one log-median monthly response per site. Calibration of the empirical interval still uses actual November observations. The scope and month criteria stay fixed.

For a sitemap with C content paths, D parent directories and L home links, keep the first flat-path rule for D ≤ 1. Otherwise use the greater of D and the square root of max(0, C − L × (1 + D)). This allows one homepage-sized listing per directory and one for the root. Cap the resulting breadth at L. Compute log(1 + breadth) separately before and after collapsing reciprocal translations, then average. These are heuristic inputs. They do not count people or visits.

These choices followed explorations of grouping, alternative directory transforms, external-link caps, recency, page counts, shrinkage and Common Crawl host ranks on previously exposed data. On identical folds of 38 development sites the [comparison](../data/studies/small-capacity.json) improved strict hits from 22 to 25 but made the worst error larger. Report both. Replay with `python -m traffic_watch.small_capacity --check`.

Use the [existing promotion check](../traffic_watch/cn_external.py) on the combined eligible new sites from 06 onward. Require at least five disjoint domains, predictions from both rules on every eligible site, no fewer strict hits and no increase in either median or P90 absolute log error, plus an improvement in at least one of those three metrics. Do not exclude misses, widen the definition of a hit or substitute a known counter in that comparison. Count repeated months only in separate evaluations. Publicly linked same-host information pages can bind the public share if their links and bytes are verifiable and the tracker is installed on the homepage. Report any ambiguous registrations separately.

第一批 7 个新站已用于修正目录和训练权重，之后不能再当成独立验证。第二次锁定同时提交初版、修订版的预测，先提交，再核对。只有新站至少 5 个、全部有双模型结果，且严格命中数、中位误差与 P90 均不退步并至少有一项改进，才用修订版替换初版。

## Additional link experiment

Starting with the next previously unseen collection after lock 08, also store a forecast with `--revised --links`. We halve the weight of an external domain linked only from the footer or credit markup. Each distinct supported chat service linked over HTTPS adds one. The per-site records contain only two aggregate counts. No account, handle or destination path is saved. Both adjustments precede log(1 + count). No external link is followed.

This third estimate is exploratory. The comparison in [small-links-results.json](../data/studies/small-links-results.json) used the 38-site development set, after trying many homepage indicators. The three sites in locks 06 and 08 had already been disclosed to the project team. Do not count them as fresh tests of the link change. Publish alongside both main models and keep the earlier promotion criterion unchanged.

## Incomplete October, a separate sensitivity test

After checking the November results we identified two sites with no complete October in the V36 primary sample and two in the V34 primary sample. Missing October was already known. The model author has not inspected their failed October counts. Fix this test before inspecting those values. It cannot provide a fresh label holdout.

1. Reuse only a verified public share for that exact host. Query the October aggregate and daily series in Asia/Shanghai, without requesting November or reading any comparison-period total.
2. Continue to require every daily bin to be present and strictly positive for a reported month. A separate forecast is possible if all available dates are unique and in October, the values are nonnegative integers, and their sum is identical to the separately returned positive integer total. Never add such a partial series to the observed-month archive.
3. Consider the last 28 calendar days. Each weekday must have at least two explicitly returned values and at least seven bins must be positive overall, including one or more in the final week. Apply the existing 1, 1, 2, 4 calendar-week weights, normalized over the reported values for each weekday. Keep explicit zeroes. Leave absent dates missing. Sum weekday means over the 30 days of November.
4. Use the worst earlier leave-domain-out historical error and widen by 28 divided by the number of positive bins in those four weeks. This is an empirical warning band. If support is insufficient, revert to the locked structural forecast. Keep the complete-prior and structure-only comparisons in every report.

10 月缺日时，仅在公开月计数与已返回的每日数求和一致、每个星期几至少提供两条记录、最近一周仍有活动等条件下试算。此项敏感性分析是在知道 11 月实测后设计的。缺日与真实零值分开处理，不能把上月部分数据收录为完整实测。

## Earlier GA4 months from one publisher

This is a separate transfer check on the [publisher's September archive](https://github.com/pgsty/pgsty.com/tree/f7e98f7e6bed673bb876bee63dd6188a091cb4a7/docs/impact-evidence). Keep all 16 hostnames in this group, counting the publisher once. No GA4 values enter training. Only include months whose first and last recorded dates are the calendar boundaries and whose recorded-day count equals the month length. The site reports filtering by hostname. Its migration procedure takes the higher daily count when streams overlap. Separate the four multi-stream histories, and flag the two sites with a visible ICP notice. The archive does not establish the GA4 property time zone. Do not merge these series with exact Asia/Shanghai PV or count them toward the model replacement decision.

- Before collecting the totals from the evidence reviewer, commit the feature hashes and all structural forecasts. Inspect one month per hostname, the latest complete one, including cases with no forecast. Use only a public same-host homepage and optional sitemap. A cross-host redirect, mirror or source tree is insufficient. Reuse the fixed November designs including their date cutoff. Convert the 30-day point for each design to the target length using `round(point * days / 30)`.
- For the temporal comparison use only the **immediately preceding complete month** of that exact host. Apply `round(previous_count * days / previous_days)`. Do not bridge a gap. Show coverage, strict hits, median, P90 and worst factor. Disclose abstentions, the single-stream subset, the filing subset and multiple streams separately. Leave zero-valued outcomes out of multiplicative errors and show them explicitly.
- These structural snapshots postdate the outcomes. Their training cohort also postdates earlier months. This is a retrospective test of transfer to a different publisher, with possible hindsight about the site's design. It cannot demonstrate that the model would have succeeded at that date. A single publisher with multiple projects and translations does not provide 16 independent trials.

同一发布方的 16 个站点单列。每个站只检验最近一个完整月，有且仅有相邻完整上月时才做上月外推。网页采集晚于目标月，模型训练也可能晚于目标月，不能当作当时的预测成绩。备案只说明页面展示的信息。归档的时区、迁移去重和实际埋点范围无法独立核实。

## Complete pipeline from lock 11 onward

The initial 12 outcomes informed changes to public link discovery. Their automatic lookup scores are retrospective. From batch 11 on, lock a second, URL-only forecast **before opening the target PV**. Pair `small-lock-NN.json` with `small-automatic-NN.json`. Preserve the structural comparison above, including the five eligible sites in locks 06, 08, 09 and 10. Do not promote a structural revision on the basis of the automatic estimates.

1. Start from the exact homepage. Accept a visible share link or a literal public widget share that matches the installed tracker. A white-labelled widget must explicitly name the same endpoint. If the homepage has a unique analytics installation and no usable public share, try one linked same-host information page. For an Astro statistics widget with a clearly labelled source repository, the local client may first read public GitHub metadata and the corresponding public widget. Require the repository to link back to the same HTTPS host. The component must render its share as an anchor. Never execute scripts, extract private keys, guess share URLs or enumerate repositories.
2. Admit only preverified, same-host public shares with a reproducible discovery path. If discovery fails, the matched October responses are unavailable, or the reconciliation fails, keep each version's original URL prediction or abstention. Ignore any analyst's direct link. Otherwise use the complete October weekday rule or, for a partial October, only the sensitivity rule committed in [9b5c97f](https://github.com/MounasCat/traffic-watch/commit/9b5c97fb79b84d40fc76f3f5969c655fa04da372). No target month requests or records are inputs to these forecasts.
3. Publish both paths and coverage. Score on all eligible hosts in these new batches, retaining failures in the denominator. Do not combine the 12 exposed cases with later blind scores. This checks reproducibility on archived responses. The public calls may fail at query time. Availability in a live run is a separate result.

从第 11 批开始，锁定两版网页预测，并同步锁定从网址能自动找到的上月信号和回退结果。归档已知有公开面板，仍存在抽样偏差。发现路径、实际联网成功率和完全没有计数器的估算误差分别报告。

For batch 12, `zhutmost.com` has Chinese posts but an English homepage, English navigation and an en-US root. Before opening the outcomes we classify this site as mixed-language, outside the Chinese-language primary group. Report the results both with and without that site. A registered root collecting a subdomain, such as the two later alias checks, is ineligible for the automatic prior path even when the reported hostname filter is exact. Include these cases separately.

Keep the original discovery rule in the first locks for batches 12 and 13. A second, experimental parser may use literal Umami configuration in public HTML metadata or a serialized Next.js Script accompanied by a matching preload and hostname. Lock a separate set of decisions on the identical inputs before opening those results. Never add these methods to previous locks or treat an empty discovery result as a zero count.

## Other public dashboards

Check [Xuanwo's public Plausible dashboard](https://plausible.io/xuanwo.io) in a separate bilingual group. The [publisher](https://github.com/Xuanwo/blog/blob/0cacf9ae1c01fa1ae6eae2ee43894bc278332732/content/2020/17-privacy.md) links the report. The homepage is in English and includes Chinese posts. No ICP filing is evident. An unfiltered property is a different observation from a hostname-filtered Umami series.

Lock structural forecasts before requesting PV. In a second step, if available, freeze the earlier October daily series and the same November weekday projection used elsewhere. No November request is allowed in either step. For each month require a public summary of pageviews and a complete matching calendar of daily totals in the property's reporting time zone. Keep visitors, visits and external imports out. Retain failures and a missing-forecast indicator. Count each hostname once for the November test, however many older months can be verified.

## Hosted Next.js installations

For batch 15, retain the two original parser outputs. The Chinese-language
homepage has Chinese posts and English navigation, with no visible ICP number.
Before requesting November counts, also lock a forecast with `--hosted`. This
allows an official Cloud preload with literal async and defer Script props,
a single installed tracker and a direct public share anchor. Require the
dashboard to confirm the host and tracker. Do not substitute a dashboard
registered to a parent domain. If a step fails, keep the original structural
forecast. Report each discovery revision separately.

第 15 批另存托管脚本的识别结果。只有首页公开链接、安装的脚本、统计面板的站点标识和主机全部吻合，才允许采用上月计数。保留旧版识别失败时的估算。

Keep `www.imhaoliu.com` outside the primary test. The public dashboard is
registered to the apex. The site publishes a Vercel rewrite to the official
collector. Retain the route evidence for the independent installation check,
but never rewrite URLs on behalf of the CLI or merge the two hostnames.

[六月长河](https://hugo.111520.xyz/) links to a
[Statcounter guest report](https://statcounter.com/p12800592/?guest=1)
covering multiple publishing routes. Freeze the structural estimates on
the homepage only. A public, whole-calendar-month pageview count for the
combined property is eligible only for a separate scope check. Do not
replace the single-host target, infer a monthly total from visits or prorate
a rolling window. Retain the lock even if no compatible label is public.

## Educational and documentation sites

Test the [Shanghai school admissions project](https://fangtuo.top/)
against the [publisher's own analytics](https://github.com/letuluvme-hub/tonyfang/tree/f920c9afc9d7073437c36b3473d3c7a6ba620ae1)
separately. Register structural estimates before reading target values. If
the local reporting calendar covers all of October with a compatible PV
definition, also lock the October weekday projection before checking November.
Keep publisher aggregates separate from the exact-host matched panels. Report
any missing dates, filters, unknown coverage or different definition.

Include [devexp.cn](https://devexp.cn/) as an independent test of coverage
on a client-rendered documentation site with a visible filing number.
Keep the precommitted abstention even if a complete target later appears.
Require a public guest report for a Statcounter comparison.

The school site's October archive has 30 reported dates, missing October 21.
Two separately dated publisher snapshots agree on the 30 reported PV fields.
Use the incomplete-month weekday rule for an auxiliary check only. Both the
missing day and 265 reported pageviews remain outside the complete-month
series. The projection is 187 PV for November. This is an analyst-identified
publisher archive, not a claim of automatic discovery.

The Docsify homepage has no static navigation. The publisher enables a
[public Markdown sidebar](https://devexp.cn/_sidebar.md). Before reading
Statcounter values, freeze a separate pilot using only the number of
distinct article paths and parent directories. Fit the log-scale regression
to the mapped content sites from the same 38-host calibration panel.
The sidebar lists 67 paths in 16 sections. Do not infer actual publication
dates or call this a sitemap. Do not upgrade the original abstention or
use the pilot for other sites without a new independent evaluation.

Before inspecting November, also lock two project-level projections from
Statcounter's public guest views. The daily query stops on 31 October.
For 六月长河 the October sum is 276 PV across all 31 positive day bins,
yielding a forecast of 263 PV. For devexp.cn only five of the 31 dates
are positive. Its formal method abstains. Record a separate sensitivity
calculation of 7 PV using the weighted weekday rule with explicit zeros.
Do not turn an omitted date into a zero or infer the local timezone.
Keep these project-level records apart from exact-host data. Do not count
two queries over the same daily series as independent measurements.

## Calendar-only comparison

A third public Statcounter project, linked from `gentryhuang.github.io`,
uses a different canonical address. Keep the structural prediction and
the project totals in a separate alias group even if a guest report is
available. Only check the published guest link over HTTPS.

For each Statcounter project with a usable history, compare two fixed
forecasts over every consecutive set of four complete, positive monthly
aggregates. Monthly zeros and missing months break the sequence. A full
calendar can include days with explicit zero views. The population is
projects reporting to this service, without an exact hostname filter.

- For the baseline carry forward the previous month's PV per day.
- For the candidate use the geometric mean of that daily rate and the
  median daily rate from the preceding three months, including that
  previous month. Convert both rates to the number of target calendar
  days and round once to whole pageviews, with a minimum of one.
- Use only previous months. Report every eligible month and a breakdown
  by project, including all misses. Report strict 1.8× hits, median and
  tail errors. This is a repeated-month test on a few projects. We already
  know the November results for two projects. Only the third project's
  counts are still unseen. Never mix these scores with cold-site estimates.
  The two rules do not change any previous October-based lock.

Extend the same calendar protocol to a fourth public project at
[yaomarkmu.github.io](https://yaomarkmu.github.io/), linked by its
[university faculty directory](https://www.cs.sjtu.edu.cn/jiaoshiml/muyao.html).
This is an English-language personal site of a faculty member at Shanghai
Jiao Tong University. It measures neither a university portal nor the
institution. Record the structural abstention separately. Apply both
calendar rules without modification and keep any unavailable months.

Retain [mldi.group](https://mldi.group/) as a separate English-language
research group's website. [The university](https://sist.shanghaitech.edu.cn/rk/main.htm)
identifies a faculty member. The group's [published homepage](https://github.com/foundation-model-research/foundation-model-research.github.io/blob/e3642f5a75e350f9093165b76ad2c37f3dbcb79e/index.html)
identifies the counter. The same project comparison applies, including
any structural abstention. Do not treat it as campus-wide data.

## Independent Cloudflare browser counter

Keep the academic homepage [fengyifan.site](https://fengyifan.site/) as a
separate UTC, publisher-property check. The owner has published [the reporting
code](https://github.com/yifanfeng97/fengyifan-site/blob/5bd42f4577054520b30ecbb0dd39a20669fce7b0/site/scripts/sync-visitors.mjs)
and archived dates. Counter values are still unopened for November. Use
only daily final pageview aggregates from the site's Cloudflare Web Analytics
report. Sampling, browser blocking and the lack of an exact hostname filter
limit comparability. The academic affiliation does not turn a personal
website into a university-wide count.

The [locked homepage](../data/studies/small-lock-yifan-01.json) has no
archive link, no date, two internal paths and no usable sitemap. Retain
abstention for all structural models and the undated diagnostic. Require
exactly one final record per UTC date and reconcile the daily aggregates
with the published computation. Do not substitute visitors, unique users
or regional rankings for PV. If October is available, register the same
last-four-weeks forecast used for the other controls before examining
November. Omit a forecast if support is inadequate. Report this manual
prior separately even if it is successful. Preserve any disagreement or
missing dates outside the monthly lookup.

The [October projection](../data/studies/yifan-prior.json) uses 31
positive daily records finalized in the November 1 snapshot, totaling
1,035 page loads. The November forecast is **932**. The collector omits
groups with no country name. Check persistence across revisions and
keep this filtered site-level series separate from host-level data.
