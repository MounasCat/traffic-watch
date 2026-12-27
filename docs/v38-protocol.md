# V38 · One paired challenger

Apply [the published V37 rules](v37-protocol.md). Do not open target reports until the forecasts for that batch are public. Neither public dashboards nor owner reports supply input features.

## Inputs and scoring

Run the V37 estimator and **one** experimental variant on the same homepage and sitemap. Keep both results. V37 remains the primary estimate. A comparison is paired only on eligible hosts with the same opportunity to predict. Preserve a missing prediction as an abstention in the eligible denominator. No switching to the more accurate point after reading the report.

- For ordinary feeds and short navigation pages, change two dimensions of the existing regression. Count distinct visible external root links with weight one and hosts with at least one deep path with weight one half. A path takes precedence. Skip recognizable traffic, sharing and filing links. Apply `log(1 + weighted sum)`. These are outgoing links, not third-party referral counts.
- Add `log(1 + sum(30 / (30 + d)))` to the existing age dimension, where `d` is the age of each distinct visible calendar date relative to 30 November 2026. The term can distinguish a sequence of posts from a single recent date. Later dates are censored. Historical pages were collected after the month ended.
- Do not change the sparse estimator. Compute the same transformation on each training peer and in every fold. Use the same 36-host reference, robust fit, caps and interval construction as V37. The [45 context records](../data/studies/cold-cadence.json) include the nine already known later sites for **evaluation only**. Only the original exact-host peers have training responses.
- These transformations were chosen using previously known studies, including comparisons of several candidate rules. The nine later sites are a historical diagnostic. They cannot certify the new rule.

## Batch 01

[Four URLs and their first attempts](../data/studies/cold-lock-01.json). All four were found through publisher-linked traffic pages before the availability or reporting scope of the November values was established. These are potential **masked-counter** cases. All four had a filing visible during discovery. No official registry check is implied. The site that could not be captured for scoring retains a missing snapshot.

Use the last pre-registered capture for comparing the two feature rules and the first network attempt for a separate availability check. A request for the first homepage initially returned an empty body. The final V37 client explicitly asks for HTML. One map lookup failed DNS resolution before a successful repeat with the same homepage. One site's robots file was unavailable in the forecasting run, so neither model has a point. Do not substitute a later success for that failure. The fourth publishes a sitemap index outside the supported scope. Retain the homepage-only estimates.

Keep unconfirmed host filters, uncertain time zones, absent calendar days, partial-site instrumentation and different months out of the exact-host test. Note the table's actual scope when quoting any supplemental figure. A lack of evidence is an outcome of discovery, never a zero-PV label.

## 中文口径

第一批四个备案线索来自站长公开的统计入口。先锁定，再判断有没有可用整月数字。两个算法共享同一次首页和地图，主估值为 V37。另算日期分布与外链类型的实验结果，两列都保留。无法出值的站不得删除。采集过程遇到的空响应、DNS 失败和抓取规则不可用单列。候选规则在旧样本上筛选过，旧数据的改善不计入新站盲测。

## Invitations from the reviewed homepage archive

Freeze [both estimates](../data/studies/cold-owner-lock.json) for **all 92** exact hosts displaying ICP text among the [470 snapshot sites](../data/studies/small-snapshot.json) in V36. We have seen their web pages. None supplied labels for the V37 reference. The added [input table](../data/studies/cold-owner-inputs.json) contains content digests, the two link counts, weighted date signal and a link-review flag. Eight have anchors whose text or destination suggests traffic information. This heuristic can miss public reports and can flag unrelated content. Keep all 92, including all eight. These predictions contain zero observations and contribute zero hits.

Check three [separate controls](../data/studies/cold-owner-controls.json) without a visible filing because their pages reference the same publishing plugin as one filing candidate. Never treat the presence of a plugin as evidence of public analytics, monthly coverage or an outcome. Reports already seen by a model developer, volunteered approximations, and self-graded entries without supporting evidence are not new independent labels. Reconcile eligible November evidence and identify repeat domains, common operators and any prior visibility before scoring.

既有 470 站页面中，92 站能看到备案号。整批提前锁定，无需知道这些站有没有公开流量。八个站的首页锚点有统计相关字样，另 84 站仅能说明该规则未匹配。此前见过这些页面，不能称为从未见过的新域名。另有三站仅作为发布插件对照。锁定数、获得实测数和命中数始终分开。
