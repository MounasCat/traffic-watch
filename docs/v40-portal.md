# One software portal, three different traffic totals

[中文核验记录](#中文核验记录) · [Prediction before measurement](https://github.com/MounasCat/traffic-watch/commit/745621c0dc8e0edeb3448f3e7ecd2e33cae91647) · [Frozen input](../data/studies/cold-lock-02.json) · [Public domain report](https://v6.51.la/s/8ze51w1tHeLPJUz)

For **foldcraftlauncher.cn**, we read the public 51.LA report for **1–30 November 2026**, inclusive. The tracker covers more than one hostname. This is one published observation, not evidence about sites with private analytics. The provider's time zone was not verifiable.

| UTC on 27 December 2026 | Event | Result |
| --- | --- | ---: |
| 18:36:48 | Published V37 and V38 predictions | 101 and 80 PV |
| 18:42:14 | First exact-domain month table | 206,215 PV |
| 18:44:20 | Same table, second read | 206,215 PV |
| 18:50:29 | Whole reporting property, separate control | 206,802 PV |
| 18:50:36 | Exact-domain daily table, all 30 days positive | 206,215 PV in total |

Both domain tables listed two hosts with **206,797** combined PV. The second host accounts for 582 pageviews. The remaining five pageviews in the property total are unexplained. The two exact-domain table responses had the same SHA-256, `7cb6ec3b960c81cce89f9dd3e90db4699897ab29105a36defe7d184dbc856e48`. The daily response digest was `58a51d3d0fb5247171e4ac3217181f46912aac49608ac8490d61d2444f8ed384`. A digest identifies the response received at the time. It cannot guarantee that today's dashboard will send the same bytes.

The public [menu template](https://github.com/XiaoluoFoxington/FCL.downsite.NEW/blob/283e258231b11b6ac393a789fc6299ad0ff53e3b/data/drawer.html#L118-L123) linked to the report and displayed a filing declaration. This differs from showing the declaration in the homepage HTML, or verifying it with the regulator. The [August change](https://github.com/XiaoluoFoxington/FCL.downsite.NEW/commit/2a6b77ccb65b34af2330330ca36baaf8e000d855) preceded the measurement window.

| Source revision | Sitemap templates | Referenced common tracker |
| --- | ---: | ---: |
| [31 Oct](https://github.com/XiaoluoFoxington/FCL.downsite.NEW/tree/88c24266c729ac9bb2f9fb65ce6c8ce6250f9410) | 11 | 11 |
| [30 Nov](https://github.com/XiaoluoFoxington/FCL.downsite.NEW/tree/19eb8614726acd77d91be17bcffe743ce71990de) | 11 | 11 |
| [27 Dec](https://github.com/XiaoluoFoxington/FCL.downsite.NEW/tree/283e258231b11b6ac393a789fc6299ad0ff53e3b) | 11 | 11 |

All three revisions used the same Git object for [the shared script](https://github.com/XiaoluoFoxington/FCL.downsite.NEW/blob/283e258231b11b6ac393a789fc6299ad0ff53e3b/js/common.js#L37-L49), `6942a3ff6044a8fd9cfcfeef7341aacd571069d9`. A reference in source cannot establish whether the script ran for every visitor, whether all paths were listed or which versions were deployed throughout November.

The primary estimate missed by **2,041.73×**. The map had only 11 entries. A user can open a download path directly and return for updates. Neither behavior requires many links on the homepage. A download count, release count or number of users cannot substitute for pageviews.

## 中文核验记录

原始估值 101 PV 与实验估值 80 PV 均在读取统计报表前公开。两次主机月表均为 **206,215 PV**，30 个日期均有正值，合计一致。两个域名合计 206,797，整个统计项目为 206,802。两者相差 5，原因无法确认。核对单一主机时只用 206,215。

10 月底、11 月底与 12 月的三个源码版本中，地图列出的 11 个页面都引用同一统计模块。备案声明见站点菜单模板，首页 HTML 本身未见备案文字。无法据此核实备案主体、完整上线历史、脚本实际运行率和统计日界。这个案例是一次严重低估，单独保留，不能并入无公开数据的备案小站盲测。后续根据这次失误提出的产品站实验也不能回填原始预测。
