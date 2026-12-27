# Do citations help on small websites?

[中文结果](#中文结果) · [Aggregate counts](../data/studies/cold-citations.json) · [Study code](../traffic_watch/cold_citations.py) · [Protocol](v37-protocol.md)

A site may have little navigation yet receive visits from links in software repositories. On **45 previously studied sites**, the number of repository owners linking to a hostname helped with some large underestimates. It also pushed small sites too high. The result changed with the search limit. There is **no new independent test** in this table.

## What we counted

On December 27, 2026 we searched public code for `"https://HOST" -repo:MounasCat/traffic-watch` using the exact hostname, once with a limit of 55 files and once with 100. The date is **after** the November target. We did not inspect private analytics, use the search rank as a predictor or transfer any search excerpt to the estimator.

For each file, take the repository owner's lowercase handle. Skip an owner matching a complete hostname label, including an owner's own GitHub Pages subdomain. Require a literal HTTPS match in the search excerpt with a hostname boundary. Count documentation files (Markdown, Org, reStructuredText, AsciiDoc or text) and paths indicating friends, link collections, bookmarks, feeds or navigation. Exclude configuration, robots, sitemap, license, security and changelog files. Count each matching owner once per target.

The archive stores just `[number of files returned, matching owner count]` for each limit. We found at least one qualifying result for 39 sites in both runs. The owner count changed on 13 sites. Sixteen searches reached 55 files, 14 reached 100. Templates, aliases, forks and self-links can survive these filters. A missing result is not evidence of zero demand. Search results change and a live code search may require authentication. The shipped estimator does not depend on that service.

## Calculation

1. Use the same historical V38 and V40 predictions as the [structural comparison](v40-activity.md). Retain the corresponding domain and source exclusions. Use just the 36 development hosts as potential reference sites. Discard peers with no qualifying citations. Keep both navigation groups in this auxiliary calculation.
2. Let the target have *n* referring owners. Use peers with at least *n* owners. If fewer than five qualify, lower the cutoff to the fifth-highest positive count and include ties. Preserve an abstention, a site with no matches, or a point with fewer than five positive peers.
3. For each peer divide its existing training response by its owner count. This response already blends the November count with the peer's typical month. Take the 25th percentile of log ratios with linear interpolation, exponentiate and multiply by *n*. **Direct** takes the larger of this result and the old point. **Half** takes the larger of the old point and their geometric mean. Round only at the end. These are diagnostic points without refitted intervals.

## How sensitive were the results?

Both splits include the same nine transfer sites. The first 36 sites are held out individually in the left columns and by whole data source in the right columns. There are 44 and 42 points respectively. Abstentions stay in the 45-site denominator. Hits require strict error below 1.8×. Both large-error columns count errors at or above 5×.

| Base | Search | Host hits | Median | P90 | ≥5× | Source hits | Median | P90 | ≥5× |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V38 | No search | 28/45 | 1.5004× | 4.5821× | 3 | 26/45 | 1.6332× | 4.4510× | 2 |
| V38 | 55 direct | 28/45 | 1.5153× | 3.7126× | 1 | 26/45 | 1.6300× | 3.6821× | 1 |
| V38 | 55 half | 28/45 | 1.4797× | 4.1502× | 3 | 26/45 | 1.6069× | 3.7849× | 2 |
| V38 | 100 direct | 27/45 | 1.4797× | 3.6668× | 3 | 25/45 | 1.6069× | 3.2451× | 2 |
| V38 | 100 half | 29/45 | 1.4797× | 4.1950× | 2 | 26/45 | 1.6069× | 3.8888× | 1 |
| V40 | No search | 30/45 | 1.4335× | 5.0266× | 5 | 27/45 | 1.4880× | 4.9636× | 5 |
| V40 | 55 direct | 29/45 | 1.5317× | 3.8570× | 2 | 26/45 | 1.5711× | 3.6950× | 2 |
| V40 | 55 half | 30/45 | 1.4596× | 4.1049× | 4 | 26/45 | 1.5247× | 3.9033× | 3 |
| V40 | 100 direct | 28/45 | 1.4596× | 3.7872× | 4 | 25/45 | 1.5247× | 3.2334× | 3 |
| V40 | 100 half | 30/45 | 1.4596× | 4.3290× | 3 | 26/45 | 1.5247× | 4.2440× | 2 |

The 100-file half adjustment to V38 improved the estimate for guangzhengli.com from 1,012 to 2,394 PV against 10,574, still a 4.42× miss. In the source split it raised www.laneljc.cn from 362 to 547 against 267, losing one hit. The direct adjustment at this limit even lost hits in both splits. A lower P90 alone is insufficient to justify adding another service to the default estimator.

We already knew these outcomes while comparing alternatives. We tried 18 additional feature fits and 72 lower-limit combinations with the smaller search cap before testing the higher cap and the half adjustment. Both searches cover the same sites. Treat this as sensitivity analysis. It provides no estimate of accuracy on unseen private sites.

~~~sh
python -m traffic_watch.cold_citations
python -m unittest discover -s tests -p 'test_cold_citations.py'
~~~

## 中文结果

用公开代码中引用该网址的仓库主账号数，测试能否识别页面少、站外入口多的小站。两次检索分别限 55 和 100 个文件，45 个旧站里两次都有 39 站找到引用，13 站的引用数随检索上限变化。搜索时间晚于目标月。账号数会受模板、转载、别名和自引影响，无法据此确认真人点击。

按训练站每个引用账号对应的流量取对数下四分位，乘以目标站的账号数，只在参照值更高时尝试上调。表中 Direct 直接采用较大值，Half 则沿对数方向只调一半。

以 V38 为例，上限 55 时直接上调，逐站留出的五倍以上误差从 3 站降到 1 站。上限改为 100 后，又回到 3 站，且达标数从 28 降到 27。上限 100 并只调整一半，逐站达标 29/45，按整批来源留出仍为 26/45。低估很严重的站有所改善，也有小站被调得过高。这批旧站参与了方案筛选，不能代替新站盲测。正式估算仍无需代码检索账号或额外网络请求。
