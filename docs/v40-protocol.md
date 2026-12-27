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
