# V40 · What if only the homepage is available?

[中文](#中文) · [URL experiment](v40.md) · [Frozen counts](../data/studies/cold-link-reference.json) · [Replay](../traffic_watch/cold_homepage_study.py)

Of the 177 sites in our two owner invitation lists, 112 received a site-specific homepage estimate, two a small group's common estimate, 55 a point from a homepage and sitemap, and eight no estimate. For 85 candidates we collected only the homepage by design. A missing map in these files does not tell us whether a website publishes one.

## What the owner can try

~~~sh
python traffic-watch-url-v40.pyz example.org --en
python traffic-watch-url-v40.pyz example.org --github-links --en
~~~

The first command reads permitted public pages from the site. The second adds an **optional** public code search when the site has enough dated or archive content but no usable sitemap. This requires an installed and signed-in [GitHub CLI](https://cli.github.com/). It shares the normalized hostname with GitHub alongside a fixed search query. The app does not read or print your GitHub token. Skip this option if you want to contact only the site.

The additional point appears as `linkCheck.estimate` in JSON. A timeout, missing CLI, incomplete response, unavailable credentials or quota error yields `unavailable`. An unsupported homepage or usable map yields `not-applicable`. A successful search with zero qualifying references remains a real zero for that feature. **The original point, interval and owner score never change.** There is no separate calibrated interval for this research point.

## Hide the target map

We used [45 known sites](v40-activity.md) with November 2026 pageviews. Withhold all panels for the target domain before fitting. Then repeat after withholding its whole collection source. Each split includes the nine later sites, which are excluded from training. In both splits, mask each target's sitemap, leave its other stored features alone, and retain the seven resulting abstentions. The three baseline fits still use their training maps and fill missing target features with the training medians. The two new fits omit map size and breadth from **all** rows.

| Observations available to the estimator | Host hits | Median | P90 | ≥5× | Source hits | Median | P90 | ≥5× |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V37 homepage | 14/45 | 2.1992× | 5.8725× | 8 | 15/45 | 2.1707× | 5.7122× | 7 |
| V38 homepage | 15/45 | 2.3602× | 4.8979× | 4 | 14/45 | 2.1922× | 4.7633× | 3 |
| V40 activity, homepage | 11/45 | 2.3278× | 5.2867× | 4 | 11/45 | 2.2108× | 5.3201× | 6 |
| Homepage + public links, 55 files | 20/45 | 1.7386× | 4.5038× | 3 | 18/45 | 1.8868× | 4.3895× | 3 |
| Homepage + public links, 100 files | 20/45 | 1.6998× | 4.2384× | 3 | 19/45 | 1.7973× | 4.2696× | 2 |

There are **38 points in each row**. Hits use strict error below 1.8× on displayed integers, with abstentions counted as misses. Quantiles use log errors only on returned points. A median below 1.8× does not imply that half of all 45 requests succeeded. We have no verified private reports for the invitation lists.

| Domain split subset | Sites | Points | V37 hits | 100-file hits | 100-file median | 100-file P90 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Target map removed | 39 | 33 | 11 | 17 | 1.7450× | 4.5787× |
| Already lacked usable map | 6 | 5 | 3 | 3 | 1.2567× | 2.9095× |
| Visible filing clue | 9 | 9 | 5 | 7 | 1.3969× | 2.3858× |
| Later sites | 9 | 8 | 3 | 4 | 2.0081× | 3.8189× |

**Where did the gain come from?** All six net extra hits compared with V37 came from the 39 sites where we deliberately removed a map. On the six that already lacked a usable map, teek.seasir.top improved from 1,437 to 6,035 against 6,789 PV. On sekibanki.genouka.top the estimate moved from 1,213 to 446 against 1,462 PV, losing a hit. The last two subsets overlap with the first two. A filing clue is not an official registry check.

## How the link feature works

1. Start with the same [V40 homepage features](v40-activity.md) for ordinary reference and target sites. Retain internal links, weighted external domains and the date feature.
2. Count the distinct repository owners that linked to this host in [public code](v40-citations.md). Remove any owner who appears in a directory path match, even if that owner also wrote a regular article. The case-insensitive path expression covers friends, links, blogrolls, bookmarks, feeds and navigation. See [the exact filters](../traffic_watch/cold_links.py). The archived rows store the number of files returned, the qualifying owner count and its directory subset. No identifiers, snippets or paths are retained.
3. Append `log(1 + remaining owners)`. Apply the existing Huber ridge regression on the resulting four inputs. Use one unrelated development site per row, the original response and fold boundaries, and the original training limits for clipping. Require at least eight comparable rows for site-specific coefficients.

This is a historical sensitivity analysis. We tried removing map inputs from training, dates, archive flags, host depth, different public citation filters and issue authors. The 100-file option was selected after comparing these outcomes. The public search took place in December after the target month. Ranking changes, spam, template reuse and missing code can alter results. The hosted API does not run a live search. No browser or private analytics login is required to reproduce the archive.

~~~sh
python -m traffic_watch.cold_homepage_study
python -m unittest discover -s tests -p 'test_cold_links.py'
~~~

## 中文

177 个候选主机里，112 个只用首页就能给出有区分度的估值，2 个只能给同组中心值，55 个同时用了地图，8 个拒估。第二批 85 个主机按设计只取首页，不能断定它们都没有地图。

本次把 45 个已知站逐一当作只拿到首页的新站。原方法逐站留出 14/45 达标，整批来源留出 15/45。把训练站的地图特征也去掉，加入 GitHub 公开代码中引用该站且不出现在友链等目录文件里的账号数后，最多取 100 个文件时分别为 **20/45 和 19/45**，有估值的 38 站误差中位数分别为 **1.70 倍和 1.80 倍**（未取整为 1.6998 和 1.7973）。7 个拒估都计入未命中。逐站回放有备案标记的 9 站中 7 站达标，备案信息未逐一官方核验。

**改善来自人为遮住地图的站。** 原本就没拿到地图的 6 站里，两个方法都命中 3 站，一得一失。9 个较晚收集的站中命中 4 站。已知答案后试过多种特征组合，引用检索也晚于统计月，结果不能推算到没有公开统计的国内小站。

默认估算只联系目标站。愿意把主机名交给 GitHub 检索时，可先在自己的电脑安装并登录 GitHub CLI，再运行 `python traffic-watch-url-v40.pyz 域名 --github-links`。已有可用地图或只够给出同组中心值时不会检索。搜索失败不会当作零引用，也不会改写主估值或参考范围。引用数与实际点击量分开记录。

## Locked invitations

Of 112 preselected homepage points, the [new snapshot](../data/studies/cold-link-lock.json) has 98 sites with a qualifying owner before filtering directories, 82 after filtering, and 26 searches at the 100-file cap. Versus V37, 58 predictions differ by at least 1.8× and 11 by at least 5×. This compares estimates with each other. No traffic outcome or accuracy is implied. The local owner reviewer reports this fixed subset separately under `homepageSubgroup` when eligible data exist.

112 个原有候选中，过滤前有 98 站找到符合条件的引用账号，过滤后还有 82 站。26 站的检索达到 100 个文件上限。与 V37 原始估值相比，58 站两次估算相差至少 1.8 倍，其中 11 站相差至少 5 倍。差异仅说明两种算法的判断不同。缺少真实月报时，无法判断哪一次更准。
