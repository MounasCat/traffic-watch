# V40 · Publisher posts and public data directories

### Scope before opening the reports

The [V37 protocol](v37-protocol.md) still applies. [Batch 12](../data/studies/cold-lock-12.json) records homepage and sitemap evidence only. The [V40 experiment](../data/studies/cold-activity-12.json) is an additional point based on that same capture. These are retrospective estimates of all November 2026 pageviews on a single host. We found the following titles or links. Their wording alone gives no assurance that they report pageviews.

| Host | Where the lead came from | Primary | V38 | V40 |
| --- | --- | ---: | ---: | ---: |
| blog.danzaii.cn | [Year in review](https://blog.danzaii.cn/p/year-in-review-2026/) linked on the homepage, also listed in [Blogstream](https://github.com/DearLicy/Blogstream/tree/2cbfaf8ecdb49716c49e5abaea726b8a8657e38a) | 1,867 | 2,385 | 2,166 |
| data.nmg.gov.cn | [Portal statistics](https://data.nmg.gov.cn/oportal/statistic/) linked from the homepage. Source · 内蒙古自治区公共数据开放平台 | 1,731 | 1,661 | 2,071 |
| www.yingkou.gov.cn | [November website supervision bulletin](https://www.yingkou.gov.cn/001/001007/001007002/20261211/7ef8ea92-b258-413e-a117-f46577e6fb4b.html) from the [municipal directory](https://www.yingkou.gov.cn/001/001007/001007002/about_ztzl.html) | 2,449 | 2,171 | 1,819 |

All three homepages display filing markers. These are publisher statements. The two institutional sites are controls only, kept outside the small-site test. The registered domain of www.yingkou.gov.cn appears in the historical ranking index. We excluded that ranking from the prediction. The first attempt could not resolve its robots file. The second used the normal Cloud HTTP proxy with no redirects and retained the failure in the record.

Exclude incomplete or annual-only reports, site updates and article counts, visitors, requests, data downloads, multi-host aggregates and unlabeled values. An owner-published report is still public. Do not add it to the private-report cohort. Do not replace an unavailable result or a prior prediction with a later one.

### 中文口径

线索只有标题或公开导航入口。三站均按同样规则先冻结 2026 年 11 月单一主机的全站估值。博客年终总结可能只谈发文情况。两个机构站只作对照，门户资源下载量、更新检查和政务新媒体数据都不能代替全站月度 PV。备案标记是站方自述。公开年报和月报不会计入未公开统计的站主盲测。

### A shared portal template

After the [batch 12 lock](https://github.com/MounasCat/traffic-watch/commit/91d20a9dca0ae0faa67317cee89ba0c40cf555be), the [Inner Mongolia public data chart](https://data.nmg.gov.cn/oportal/statistic/) showed **110,209** for November 2026. The line is labeled 网站访问量, separate from API calls and downloads. No verified PV definition, daily reconciliation or time zone was available. It cannot be scored as PV. Source · 内蒙古自治区公共数据开放平台.

[Batch 13](../data/studies/cold-lock-13.json) covers zwfwj.chifeng.gov.cn. Its root hosts a department site and [a subpath](https://zwfwj.chifeng.gov.cn/oportal/index) hosts the data portal. The [link](https://zwfwj.chifeng.gov.cn/oportal/statistic/) appeared twice in the portal navigation. The site-wide primary estimate is 2,636, with V38 at 2,949 and [experimental V40](../data/studies/cold-activity-13.json) at 2,671. We will not assume that the chart covers both applications.

For an auxiliary comparison, use **one** cross-portal proxy for the ambiguous figure. The Inner Mongolia portal listed 38 departments, [Chifeng](https://zwfwj.chifeng.gov.cn/oportal/index) 32 (HTML SHA-256 `3686ac278d39f81cefd73f293c2719ae4102f180391c11ece580c81859fad78d`). At the same count per listed department the result would be round(110,209 × 32 / 38) = **92,808**. These two portals serve different jurisdictions and may share users or infrastructure. There is no claim that the ratio reflects actual government demand. Record whether the label and month match, even if the comparison fails. This proxy uses no count from Chifeng. It is not an estimate of whole-host PV.

两站都显示已开放的部门数。只做一次同口径敏感性比较，用内蒙古站的 11 月“网站访问量”按部门数换算到赤峰。赤峰主机根路径还有部门网站。即使月报可用，也不能由子系统推断主机全站的 PV。两个站都不计入独立小站盲测。

## What the four reports actually cover

We checked each linked page after publishing its corresponding lock. All four homepages showed a filing marker. **None supplies a qualifying month.** These four additional public leads form a separate group from the [earlier 16](v40-validation.md#sixteen-public-leads-after-release) and the 177 private-report invitations. The released offline checker has not changed.

| Source | Observation | Reason to exclude |
| --- | --- | --- |
| Danzaii | The linked year in review contains no whole-site monthly PV. | Personal account, no comparable total. |
| Inner Mongolia | November 2026 is present. The [guide](https://data.nmg.gov.cn/oportal/footer?source=user&id=f58f32f5da454058ac9400353979e450) does not define the unit of the site's visit chart. | Cannot convert visits into pageviews. |
| Yingkou | The November bulletin describes supervision of sites and government social media. | The bulletin gives no monthly PV for the host. |
| Chifeng | We checked the chart after the [batch 13 lock](https://github.com/MounasCat/traffic-watch/commit/b3672a05eedcd396181f6c490f4a80744915e7f9). It lists May through December **2025**. | Wrong year. The [guide](https://zwfwj.chifeng.gov.cn/oportal/footer?source=user&id=f58f32f5da454058ac9400353979e450) does not establish whole-host scope. |

This leaves no paired observation for the department-count calculation. We retain only the Chifeng calendar labels and evidence digests. No chart values from that publisher enter the dataset. See the [Chifeng terms](https://zwfwj.chifeng.gov.cn/oportal/footer?source=state&id=f58f32f5da454058ac9400353979e450) and [Inner Mongolia terms](https://data.nmg.gov.cn/oportal/footer?source=state&id=f58f32f5da454058ac9400353979e450).

### 揭晓记录

四站里只有一个是个人博客，另三个是机构对照。博客年终总结和营口监管通报均未给出全站月度 PV。内蒙古图表在 2026 年 11 月标出 110,209 次“网站访问量”，指标定义、全站范围、逐日加总与时区均未能核齐。赤峰图表只列 2025 年 5 月至 12 月。原先预留的部门数换算缺少同年月的对照值，无法计算误差。两份图表均未进入训练或评分。

来源　[内蒙古自治区公共数据开放平台](https://data.nmg.gov.cn/oportal/statistic/) · [赤峰市公共数据开放网](https://zwfwj.chifeng.gov.cn/oportal/statistic/)

### Replay

Run `python -m traffic_watch.cold_followup --publications` with the [development dependencies](../requirements-dev.txt) in a checkout containing this supplement. It checks the [screening manifest](../data/studies/cold-publications.json), host coverage, acquisition order and frozen estimates. Adding `--cache DIR` compares locally held originals named by SHA-256, including the calendars returned to the published charts. HTML and third-party scripts are not redistributed. The timestamps are recorded observations. File hashes cannot establish what the publisher meant by a visit.
