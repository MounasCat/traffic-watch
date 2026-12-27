# V40 · Five additional public leads

[中文](#中文) · [Rules and source links](v40-protocol.md#additional-public-leads) · [Prediction commit](https://github.com/MounasCat/traffic-watch/commit/9b0d8ba0742702d8c7692bf88445afdff373ffe2)

We locked these November 2026 estimates on December 27 at 21:39:07 UTC, before checking access to the published reports. Four sites yielded an estimate. **No eligible monthly observation was obtained.** None of these leads contributes to an accuracy score, the 177 private-report invitations or the 564-host checker. A dash means no point. Every number in this table is an estimate.

| Exact hostname | V37 | V38 | V40 activity | V38 with citations | Homepage with links |
| --- | ---: | ---: | ---: | ---: | ---: |
| blog.stapxs.cn | 1,271 | 925 | 1,082 | 962 | — |
| calvin-xia.cn | 345 | 189 | 234 | 189 | — |
| onedayxyy.cn | 5,663 | 2,350 | 2,296 | 2,350 | — |
| www.aiheadn.cn | 880 | 1,005 | 1,024 | 1,005 | 484 |
| wyz.sakura-v.cn | — | — | — | — | — |

- **blog.stapxs.cn** linked a status page. The saved static HTML did not establish the tracker identity. The status host's rules declined collection.
- **calvin-xia.cn** linked a dashboard on the same analytics host as its tracker. Its access rules excluded the sharing path. A public link alone cannot establish a count.
- **onedayxyy.cn** had no matching public link on the live homepage. We did not follow the pointer in a copied page.
- **www.aiheadn.cn** is related to an earlier candidate. Its tracker and dashboard used the same host. That host returned HTTP 503 twice for its access rules, so we stopped before retrieving any report. All three public code owners matched directory files, leaving zero qualifying owners for the last column.
- **wyz.sakura-v.cn** had a broad exclusion and an explicit root exception. The frozen collector declines any matching exclusion. It stopped after reading the rules, with no homepage or estimate.

The homepage captures for the first, second and fourth rows passed the filing text check. The old detector missed the Gansu prefix 陇 in the visible ministry link on onedayxyy.cn. New captures recognize that prefix. Replays retain the original flag. The final lead had a declaration in source. Publisher statements are not independent verification of filing status or ownership. A link, installed tracker or deployment record cannot prove November coverage.

Run `python -m traffic_watch.cold_fresh`. This verifies digests and reproduces the estimates from the locked [captures](../data/studies/cold-lock-05.json), [activity model](../data/studies/cold-activity-05.json) and [citation counts](../data/studies/cold-citations-05.json). With `--cache DIRECTORY` it also checks original capture bytes by digest. The command does not contact any publisher or reconstruct a dashboard. The access observations above are dated field notes. No analytics IDs or private exports are included.

## Three institutional controls

[Pre-registered comparison](https://github.com/MounasCat/traffic-watch/commit/09a108f0285d190a12952da28c44574a3f18a7bd) · [Rules](v40-protocol.md#library-and-research-controls)

All three homepages carried a filing declaration. We published the additional [capture records](../data/studies/cold-lock-06.json) and [separate controls](../data/studies/cold-control-06.json) at 21:52:06 UTC. We had already screened the homepage labels. The first follow-up was at 21:52:28 UTC. The same verification command checks both files.

| Website | V37 primary | What we found |
| --- | ---: | --- |
| [Haizhu District Library](https://www.gzhzlib.cn/zzjg/list_8.aspx?lcid=5) | — | The statistics index listed 2017 and 2018. The [annual reports](https://www.gzhzlib.cn/zzjg/list_8.aspx?lcid=3) went up to 2023. |
| [Capital Normal University Library](https://lib.cnu.edu.cn/) | — | The footer exposed no dated monthly series. |
| [National Ecology Data Center](https://www.nesdc.org.cn/) | 1,160 | A view count sorted datasets. It did not describe the entire site's monthly traffic. |

A shared 7,430 PV center for the two libraries is useful only for comparison. Neither library received a primary estimate. All three outcomes are missing.

## 中文

本次先锁定五个主机的 2026 年 11 月估值。表中依次为主估值、更新节奏、活跃度、引用量和剔除目录后的首页实验。横线表示拒估或不适用。**四站有估值，能核对全月实测的站点为零。** 此表不并入 177 个站主候选、564 个归档主机或任何命中率。

前三个能确认备案标记的首页分别是林槐的杂货铺、Calvin Xia 和爱喝 ad 奶。前两站的统计服务访问规则限制读取。第三站和已见候选同源，统计服务的规则文件两次返回 503。One Blog 的线上首页有以“陇”开头的备案链接，旧版漏识别。新版修复了识别，历史记录保持不变。线上首页没有确认源码副本中的分享入口。最后一个候选同时声明全站限制和首页例外，原采集器保守拒估。备案文本仅为站方声明，无法证明当月覆盖、域名筛选或站主身份。以上情况均作为缺测保留。

另在 [三家备案机构](#three-institutional-controls) 做对照。海珠区图书馆统计目录只有 2017、2018 年两项，首都师范大学图书馆页脚无逐月日期，国家生态数据中心的访问量用于数据集排序。三站都没有可核验的 11 月官网 PV。两家图书馆的同组中心 7,430 次不能替代原有拒估。
