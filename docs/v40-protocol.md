# V40 · Public inputs before inspecting traffic

Continue the [V37 scoring rules](v37-protocol.md) and [V38 paired comparison](v38-protocol.md). Each new batch freezes primary and experimental estimates before inspecting any report. Preserve the original candidate records, time zone, failed requests and abstentions. A project-wide property does not establish exact-host PV.

## Two public source leads

The [second paired lock](../data/studies/cold-lock-02.json) uses only the **live** HTTPS replies for the target hosts, after discovering the sites in public source repositories. The target is November 2026, all paths on one exact hostname, Asia/Shanghai, with a reconciled positive daily series. These two reports were discovered through public links and do not belong in a private-report cohort.

- For foldcraftlauncher.cn, the first attempt to get robots.txt failed. After recovery the homepage and robots file matched the [public source](https://github.com/XiaoluoFoxington/FCL.downsite.NEW/tree/283e258231b11b6ac393a789fc6299ad0ff53e3b). A live sitemap contains 11 URLs. A linked menu template contains a filing declaration. The original homepage HTML has no visible filing text. Retain the distinction.
- For linji1.github.io, the [repository](https://github.com/linji1/linji1.github.io/tree/eb48fe8667dcde3f7cb0d5e5463ac649384a2a00) also refers to other domains. Use only the live host. Keep any shared counters or ambiguous filings separate from exact-host evidence. Never transfer results from the associated .cn domain.

## 中文口径

记录原始尝试和成功读取的页面。公开源码只提供发现线索，按在线首页与可用地图锁定两组估值。抽屉菜单里的备案声明、其他域名复用的备案信息和首页可见编号分别记录。只有主机、统计周期、全站覆盖和逐日合计均能核实，才进入对应成果组。

## Supplementary academic control

[Batch 03](../data/studies/cold-lock-03.json) covers the personal academic homepage jinxin.me. This site offers a public analytics link and shows no visible ICP filing on the sampled homepage. Keep it out of the ICP and private-report tests regardless of outcome. Its HTTPS root was captured at 18:43:54 UTC. The receipt time records completion of the URL checks. Neither of the two default sitemap paths returned a map.

另锁定一个教师个人主页。首页未见备案号，且有公开统计入口。只作学术个人站对照，不并入备案小站或无公开报表测试。

## Product and documentation controls

After seeing a severe underprediction for a software site in batch 02, we designed [one separate candidate](../traffic_watch/cold_product.py). The two [batch 04 hosts](../data/studies/cold-lock-04.json) were discovered through links to public reports. Neither has a visible ICP filing on the archived homepage. They are supplementary product controls. Their results cannot establish performance on private sites, regardless of accuracy.

The [additional points](../data/studies/cold-product-04.json) were recorded before requesting those reports. Require an undated homepage with no archive link, an explicit software, download, utility or documentation cue in the title or description, and a valid map. Take log content volume, with the existing translation adjustment. The 36-site panel contributes 30 known maps, only four of them from sparse sites. Use separate feed and sparse intercepts, one shared slope with penalty 2, Huber cutoff log(1.8), and the observed training range as a cap. Predict the sparse intercept plus the shared size effect. This alternative does not read the host's filename, ranking, tracker, listing or traffic. Keep the original and experimental V38 predictions independent of this comparison. No extra fetches.

Score using the same rules. Keep missing values, host subsets, provider-local time and unreconciled totals separate. This product diagnostic cannot replace the primary model based on these two cases. Include earlier software cases only as retrospective checks.

另锁定两个无可见备案号的产品站对照。针对无日期、无归档入口、明确提供下载或文档的页面，实验使用站点地图内容量，不用首页链接数作为上限。两个站进入试验前已看到页面结构，未查看流量报表。该方案在得知之前软件下载站严重低估后提出，原例不再作为新模型的盲测。

## Additional public control for a municipal department

The [department lock](../data/studies/cold-civic-01.json) covers yjgl.sz.gov.cn. The discovery step used the province's search results by title. The homepage shows an ICP declaration. We have not read the articles. The latest identified monthly title is for **October 2026**. Check that announcement first, distinguishing pageviews from unique visitors, publisher data from article views, and single-month totals from cumulative counts. The 11 earlier titles serve only to check period definitions and continuity. They cannot add independent sites. If a November release is found, use the November points separately.

The first DNS lookup failed. A second public collection through the Cloud HTTP proxy retrieved the root and an XML response. The standard parser did not accept the map. No redirects, subdomains or article pages contributed. The model was calibrated for November 2026 using a December snapshot. Scale the fixed point by 31 / 30 for this supplementary October comparison, without changing the published November value. Both V37 and V38 give 7,678. This assumes a stable daily rate. It cannot establish forward accuracy.

For a separate field check, take all three outside agencies in the archived [government website reports](../live/src/cn-reports.js) with a 2025 annual total and a hostname starting with `yjgl.` or `yjglj.` under `gov.cn`. Use the median annual count multiplied by the number of days in the target month and divided by 365. This predicts 145,042 in October. The peer totals vary by nearly three orders of magnitude. Treat this as a rough diagnostic. No annual rate is a measured month. Neither the site nor the estimate belongs to the private small-site trial.

深圳这家部门网站的月报只作跨领域对照。先锁定 10 月与 11 月两组估值，再核对官方发布的浏览次数、范围和时间。10 月按原估值乘以 31 / 30，11 月保留原值。早期月份仅复核连续性，不增加独立站点数。另以三家同类外地部门的年报中位数按天折算，单列为估值。锁定前仅查看标题、首页和站点地图。

## V40 activity comparison

The previous 36 development sites and nine transfer sites have known outcomes. We examined their scores while choosing the formula, including **72 combinations** in the final structural comparison. That entire history is exploratory. The new option does not replace the V37 primary or the V38 comparison. It is not an independent validation on those 45 hosts.

For non-sparse sites use the same five inputs, loss, calibration panel and availability rules. Add visible internal paths to the translation-adjusted map volume before taking log1p. A missing map stays missing. These counts can overlap and serve only as a proxy for size. Retain the breadth and navigation axes. Add one pseudocount to the V38 weighted outgoing domains. Replace its sum of log age and log recent date mass with the larger of those two transformed values. Both come from the same visible dates. Keep the sparse group unchanged. Use exactly the same transform in each training fold. This comparison needs no extra requests.

The code exposes a separate `--activity-check`. Keep every original estimate or abstention on the 177 prior invitations. Record the new points separately before comparing any private reports. Do not select the nearest model per site or change thresholds after a report arrives. The earlier [acceptance rules](v37-protocol.md) still apply.

本次在已见答案的旧站上比较过多种方案，最后的结构试验就有 72 种组合。V40 只增加单列的研究估值，所有原始主估值、拒估和验收条件不变。日期较少且导航有限的站点可能依旧出现数量级误差。

## Additional comparison for homepage invitations

[The original homepage trial](v40-homepage.md) compared the known 45 sites and was used to choose this method. For independent review, keep the V37 primary and earlier research points untouched. Freeze the [additional counts and predictions](../data/studies/cold-link-lock.json) for the 112 original invitations with site-specific homepage points. They comprise 37 in the initial batch and 75 from the root-only collection. Exclude the 55 with usable maps and two group-center estimates from this particular comparison. Eight abstentions remain in the full trial.

Count public links as specified in the [homepage method](v40-homepage.md), using the first 100 public code results as of December 27. Zero qualifying accounts is allowed. Failures cannot be treated as zeros. Preserve every opportunity selected by the original evidence type. No private site report has been inspected. Require prior publication of this separate lock as well as the original estimates before admitting a reviewed report to this paired check. Site owners need not publish any sensitive reports.

从两批站主候选里预先取出 112 个有独立首页估值的主机，固定检索汇总和实验值。两批分别 37 和 75 个。该对照只适用于此子集，原有 177 个候选和原始估值全部保留。这 112 个站并非全部实际缺少地图。只核对本次预测与原始估值均先于实测披露的站。

## Additional public leads

Record the original opportunities in [batch 05](../data/studies/cold-lock-05.json), including unavailable pages and abstentions. Freeze the [V40 activity points](../data/studies/cold-activity-05.json) on precisely those same captures. For discovery we inspected public source, site links and deployment records. No analytics report has been opened before this lock. The primary forecast is V37. The two research alternatives are V38 and V40. Do not select the closest of the three after reading the report.

- [calvin-xia.cn](https://github.com/Calvin-Xia/Calvin-Xia.github.io/blob/4933c60b54fee6989a748dd85b27792c83824afb/src/components/Footer.astro#L18-L27) has a public sharing link and a filing declaration in the source footer. At the two month boundaries, all 12 Astro page templates reference the same layout with a tracker. The [October 31 deployment](https://github.com/Calvin-Xia/Calvin-Xia.github.io/actions/runs/41182707351) succeeded at 08:00 UTC, before November began in Shanghai. This cannot prove uninterrupted tracking.
- [www.aiheadn.cn](https://github.com/2585570153/ad-start/blob/8ba2ded3f870f715c3c5b78a667ef476ff9fcb46/src/components/footer.astro#L40-L54) is related to a previously seen host under aiheadn.cn. Treat this as an alias check even if a report for the www host is available.
- [onedayxyy.cn](https://github.com/huanle-chang-driscolls/chlfantasy.github.io/blob/a311e7ebc0d7f9702c01f91a5c0a35136a96bc73/index.html#L163-L168) appears in a copy of a page on GitHub. Require the live site to confirm the link before following it. Discard the lead if the page is no longer publicly linked.
- [blog.stapxs.cn](https://github.com/Stapxs/Blog/blob/813d2e35e17603a3a372ac0f3de6c7821dacd645/src/components/Header.tsx#L88-L91) has a public entry under the statistics label. The [footer](https://github.com/Stapxs/Blog/blob/813d2e35e17603a3a372ac0f3de6c7821dacd645/src/components/Footer.tsx#L12) declares a filing. The available repository history starts on November 3. A [December build](https://github.com/Stapxs/Blog/blob/0b99af835dca7582f262c8100450b24b3eaddacf/index.html) includes the public link and filing. Verify installation and month coverage separately.
- [wyz.sakura-v.cn](https://github.com/WYZ-62/wyz-logo/blob/64407e35ea7472b26feff08e1d2d1a421e2a8bf6/src/config.ts#L507-L514) has a filing declaration in the configuration. The [configured host](https://github.com/WYZ-62/wyz-logo/blob/64407e35ea7472b26feff08e1d2d1a421e2a8bf6/src/config.ts#L26-L31), enabled analytics and [tracking component](https://github.com/WYZ-62/wyz-logo/blob/64407e35ea7472b26feff08e1d2d1a421e2a8bf6/src/layouts/partials/AnalyticsScripts.astro#L470-L485) are present before November. Confirm the current live site and its public reporting setup. A widget alone cannot establish month or hostname coverage.

Use only explicit public dashboard links and the aggregates available there. Check **November 2026 in Asia/Shanghai**, all paths, PV, the exact host, a monthly total and a matching 30-day series. Keep zeros, partial coverage, unknown time zones and unverified hostname scope distinct. Do not count any of these public leads as private owner confirmations. A filing string is a site declaration, not an independent government check.

本批候选只作公开对照。按原样保留同源域名、失败记录和拒估。备案声明来自网站或其源码。先锁定三套估值，再查站方公开分享的统计。项目合计、主机范围不明、时区不明、漏记和零值日分开记录。

### Secondary public citation check

Record [two additional diagnostics](../data/studies/cold-citations-05.json) for all hosts in this batch before opening any analytics. Reuse the exact HTTPS hostname to look for references in public code, up to 100 file matches, with the same [eligibility and extraction rules](v40-citations.md) as in the historical screen. For the V38 point, take the higher of that point and its geometric mean with the citation-derived lower quartile estimate. No citations or insufficient reference hosts means unchanged. For supported homepage estimates with no usable sitemap, include a second result, `homeLinks`. Use the [V40 link experiment](v40-homepage.md) after removing owners associated with directory files. Never fill in an abstention. This optional signal needs an additional search. It does not enter the primary or the offline URL estimate.

另在看报表前用公开代码引用量做两项补充对照。限前 100 条检索结果，在 V38 估值和引用参照之间按对数取中点，只上调，不填补拒估。若无可用地图且首页特征足够，另用剔除目录文件后的引用数做一次首页实验。主成绩仍按 V37 计算。

## Library and research controls

We found a [statistics listing](https://www.gzhzlib.cn/zzjg/list_8.aspx?lcid=5) on the Haizhu library site and visit-related labels at [Capital Normal University Library](https://lib.cnu.edu.cn/) and [a scientific data center](https://www.nesdc.org.cn/). The labels alone do not establish any website PV. Save [the three primary opportunities](../data/studies/cold-lock-06.json) and [exploratory points](../data/studies/cold-control-06.json) before reviewing the listing or looking for any reports. All three homepages show an ICP-style notice. They are institutional controls, outside the independent-site sample.

For November 2026, V37 and V38 both abstain on the two libraries. Keep those refusals. Record 7,430 PV separately for each, the same reference center from five sparse peers, with no customization for a library. For www.nesdc.org.cn, compare V37 at 1,160, V38 at 1,760 and V40 activity at 1,511. Do not convert in-person attendance, dataset downloads, visitor counts, all-time counters, projected monthly averages or section views to sitewide monthly pageviews.

图书馆和科研机构只作额外对照。先固定两次拒估和一个主估值，再核实“数据统计”“访问量”是否指官网全部路径的自然月浏览次数。两家图书馆的 7,430 次是同一组五站的参考中心，不是独立估值。读者到馆人次、数据下载量、访客数、累计访问等均不计为月 PV。
