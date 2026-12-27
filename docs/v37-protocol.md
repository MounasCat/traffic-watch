# V37–V40 · Testing small sites without reading their counters

[中文](#中文口径) · [Previous protocol](v36-protocol.md) · [V34 eligibility](v34.md)

## What counts as a new result

We want to know how close a **URL alone** gets on a previously unseen, unranked independent site in mainland China. The outcome is whole-site pageviews on one exact host for **November 2026**, midnight to midnight in Asia/Shanghai. One host gets one vote. This is a retrospective experiment. A December homepage can reflect later changes even when we censor dates after November. We do not claim to forecast the future.

The primary group needs evidence of an ICP filing **and** an independent owner record for a site without a public traffic report found in our checks. An owner can keep their analytics private and share just the aggregate, calendar reconciliation, scope and evidence. A missing link on the homepage cannot prove that no report exists. State which surfaces we checked and distinguish filings verified at the official registry from numbers displayed by the publisher. An ICP number alone does not prove server location. An empty group stays empty.

Report **separately**:

- Sites selected through a public counter whose values were hidden from the estimator. Include a distinct ICP subset. This is a proxy experiment for sites with no public analytics.
- Chinese-language sites without filing evidence, other languages, and larger or ranked sites. Site size is unknown at prediction time. Show a descriptive under-1,000 PV cut after scoring, without removing high outcomes from the main denominator.
- Other months, time zones, publisher-only claims, multiple hosts or mixed paths, incomplete daily series, and sites with conflicting evidence. No extrapolation from UV, visits, hits, annual totals, cumulative counters or rolling windows.
- Any development sample, older release benchmark, repeat domain, alias or owner-related site. Existing measurements may help design the system but do not become new blind tests.

## Sequence

1. Use the archived V36 studies for development. Rebuild the comparison on exact hosts, removing the two www + apex unions in both fitting and evaluation. Use domain and collection-batch holdouts. The nine later V36 exact hosts are a historical transfer check, already known. Gap cases stay out of the clean training pool.
2. A separate discovery pass can identify a domain, provenance and eligible period. Do not give the estimator the outcome, rankings, tracker identity, filing, venue of discovery or a previous month of the target. If amounts have already been inspected by the person or process choosing a rule, classify them as development evidence. Document loss of blinding or selection by availability.
3. Freeze the rule, input digests, aggregate structure, point (or abstention) and reference limits for **every attempted host in each evaluation batch**. Publish the Git commit on a public branch before opening the outcomes. Record each commit, later changes to eligibility or extraction and every failure. Preserve the first result even if a subsequent rule looks better. Any rule developed with those labels needs fresh hosts. Keep public commits free of private dashboard credentials and individual visitor information.
4. Require opt-in publication or owner consent, unfiltered pageviews for that host across all paths, a matching installation or publisher evidence, all 30 daily bins positive, and an equal monthly total. Never silently change a host filter, reporting scope or clock. A valid month can contain zero days. This conservative test cannot distinguish true zeros from outages, so report those cases separately with the observed sum and a warning about upward selection bias. A zero total has no finite multiplicative score.
5. Compare the integer shown to the user with the observed count. A hit requires `5 × max(point, actual) < 9 × min(point, actual)`. Exactly 1.8× misses. Count an abstention as a miss among eligible sites. Report predictions / eligible, hits / eligible, median, P90 and maximum on covered sites (interpolate on absolute log errors). Show each row and give interval coverage separately. Wider intervals cannot improve the point score. Unavailable truth contributes to the collection ledger, never to the error denominator.
6. Keep any challenger identified on these data experimental until a new, common evaluation set includes at least five independent eligible hosts, with no loss in coverage, hits, median or P90 against the locked comparator and improvement in at least one error measure. Report small samples as such even if they pass. A release can improve coverage, reproducibility or risk reporting without changing the default point.

## 中文口径

目标是输入网址后，不读目标站任何月份流量，估算 **2026 年 11 月北京时间整月、单一主机名、所有路径的 PV**。12 月采集的页面可能已经变化。这是回溯盲测。先在 GitHub 公开逐站预测或无法出值的原因，再核对结果。接触过答案后改过的规则，另找新站复验。

优先找有备案证据、未找到公开流量报告且站长愿意给出整月汇总的独立小站。官方查询、页脚自报、中文内容分别记录。隐藏公开计数器的试验单列。没有合格样本就写零，不将其他组填入。站点的访问人数、访问次数、文章阅读量、年度数字或过去 30 天都不能代替整月全站 PV。

核对主机、安装、日期、时区和逐日合计。零日、缺日、混合主机、其他月份与时区分开列示。要求每日为正会偏向活跃网站。每站只算一次，严格小于 1.8 倍才达标。无法给值的合格站计入未命中。只有缺少可核对真值的站不进误差分母，仍保留采集结果。比较命中、覆盖、中位、P90 和最差误差。开发集和历史复测成绩均不当成新站成绩。

## Journal pilot · 01

[Three exact hosts](../data/studies/cold-journals-01.json) display different suffixes of the same ICP number. Each uses a different site-linked 51.LA property. Analyze the three as one publisher in a separate public-counter pilot, even if they have complete months. The estimator was allowed one tightly constrained, literal, same-origin language landing page from a tiny script-only homepage. No script was executed. No other page, tracker or ranking informed the point. All three lacked a usable sitemap. The rank flag is for eligibility only.

Verify November first. If a report offers a different whole month, preserve the period and record that result separately. Do not convert a partially visible calendar, rolling window, visit or visitor metric to a November pageview count. With only one publisher these sites cannot authorize a change to the default estimator.
