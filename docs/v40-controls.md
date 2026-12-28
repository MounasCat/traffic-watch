# V40 · Do public references help in other months?

[中文结论](#中文结论) · [Original formula](v40-citations.md) · [Historical calendars](v40-validation.md) · [Study rules](v37-protocol.md)

Adding public references gained one hit in 45 known sites in November 2026. Over **193 earlier site-months** the same rule gained three hits and lost two. One loss was on an ICP-marked site. The rule changed **none** of the 36 earlier results on nine transfer hosts. We kept the URL-only estimates and all owner-trial predictions unchanged.

For example, `blog.onew.us.kg` reported 313 pageviews in August 2026. One qualifying author was visible in the search. Raising the retrospective estimate from 530 to 569 changed the error from 1.69× to 1.82×, turning a hit into a miss. In another group, one author's link helped `www.alanwang.site` move from 302 to 454 against 634 pageviews in November. A link cannot tell us how many people followed it.

## Nine additional historical controls

The nine sites below have already published outcomes. They are distinct from both the 36 development hosts and the nine transfer hosts. None joins the private-report sample or the 45-site scorecard. We replayed the November 2026 estimates using [derived homepage features](../data/studies/cold-controls.json), verified their source hashes and reused a map only when tied to that same homepage. These are post-hoc estimates from later snapshots.

| Host | Complete months | Nov PV | V37 | V40 activity | Why separate |
| --- | ---: | ---: | ---: | ---: | --- |
| azuma.mstzuomu.space | 2 | 281 | 1,678 | 1,176 | Counter registered on parent domain |
| hoa.moe | 4 | 78,147 | 445 | 681 | Ranked, homepage and map refer to different captures |
| lruihao.cn | 6 | 3,929 | 1,300 | 1,484 | Ranked |
| seasir.top | 1 | 2,698 | 2,046 | 1,583 | Same parent domain as a training site |
| www.alanwang.site | 10 | 634 | 332 | 302 | Counter registered on parent domain |
| www.imhaoliu.com | 6 | 439 | 2,309 | 2,081 | Counter registered on parent domain |
| www.imrising.cn | 7 | 931 | 1,042 | 1,083 | Counter registered on parent domain |
| zhoukanglei.github.io | 1 | 838 | 2,609 | 1,025 | English content |
| zhutmost.com | 6 | 695 | 173 | 181 | Mixed language |

Each month is a separate all-path total filtered to the exact hostname. A parent-domain registration cannot establish that every page on its subdomain was tracked. We held out `teek.seasir.top` when evaluating `seasir.top`. We kept only the archived homepage for `hoa.moe`. Two other apex/www pairs share homepage captures and trackers. Their 28 separate host-months are unscored.

A local audit matched 142 monthly and daily response digests to the published files. The nine controls account for 43 monthly totals and 1,308 positive dates. The four alias hosts account for the other 28 totals and 856 dates. Each daily series reconciled to the corresponding exact-host count under the Asia/Shanghai calendar. The replay uses the existing public study files and checks dates, query scope and sums. Publisher response bodies are not redistributed.

Using the [calendar scaling rule](v40-validation.md#matched-historical-checks), V37 scored 13/43 and V40 scored 12/43 across the additional controls. The two homepages with ICP evidence, `azuma.mstzuomu.space` and `seasir.top`, contribute just three months. Both models hit one out of two in November and two out of three across months. We have no official registration verification.

## One rule, earlier dates

We reused the [direct lower-quartile adjustment](../traffic_watch/cold_citations.py) for issue authors. The inputs are the original V40 activity estimate, a count of qualifying authors linking the target and comparable counts for the training sites. The same target-domain and source exclusions apply to both stages. The output is a 30-day integer, then scaled once to the exact month length. A hit requires `5 × larger < 9 × smaller`. A missing point counts as a miss, and is left out of quantiles.

For each exact host, use the [same public GitHub issue search](v40-citations.md#does-a-link-from-before-november-help) on 27 December 2026. Restrict the resulting set to issues created and last updated before midnight UTC on the last date preceding the target month. For August this means before 31 July at 00:00 UTC, a conservative buffer before 1 August in Shanghai. Count each qualifying author once per host and cutoff. We retain no author accounts, links or text. For each earlier month, a search returning fewer than 100 issues and zero qualifying authors remains at zero. The [additional counts](../data/studies/cold-issue-calendar.json) cover the nine original positive hosts, one capped result and all nine controls. The first number in each entry is the search size, followed by 13 cumulative counts. All original November counts match the release.

This reconstructs subsets of a fixed modern search. It misses deleted or subsequently updated posts and older results beyond the 100-issue limit. The reference PV levels still use the November training archive. This cannot establish performance using only information available at an earlier date.

| Split | Period | Changed points | Hits before → after | P90 before → after | At least 5× |
| --- | --- | ---: | ---: | ---: | ---: |
| Domain plus transfer | Nov 2026 | 3/45 | 30 → 31 | 5.03× → 4.34× | 5 → 4 |
| Domain plus transfer | Previous 12 months | 11/193 | 97 → 98 | 6.61× → 6.23× | 26 → 25 |
| Source plus transfer | Nov 2026 | 2/45 | 27 → 28 | 4.96× → 3.90× | 5 → 4 |
| Source plus transfer | Previous 12 months | 10/193 | 93 → 95 | 7.40× → 6.88× | 27 → 26 |
| Additional controls | Nov 2026 | 2/9 | 3 → 4 | 8.97× → 6.02× | 1 → 1 |
| Additional controls | Previous 12 months | 10/34 | 9 → 12 | 5.12× → 5.12× | 6 → 6 |

Both main splits reuse the same hosts. Do not add their denominators. Giving every host equal weight in the earlier domain split moves the average hit rate from 51.01% to 51.40%. On the earlier ICP-marked observations the same split lost a hit, from 26/49 to 25/49. On the nine additional controls, **all four net gains** across 43 observations come from one host. A few repeated hosts can dominate the apparent improvement.

## Offline replay

Use a checkout with this supplement and the [development dependencies](../requirements-dev.txt). These commands run without a GitHub account or a network connection.

~~~sh
python -m traffic_watch.cold_issue_calendar --rows
python -m unittest discover -s tests -p 'test_cold_controls.py'
~~~

[Control estimator](../traffic_watch/cold_controls.py) · [Calendar comparison](../traffic_watch/cold_issue_calendar.py) · [Exclusion and cutoff tests](../tests/test_cold_controls.py)

## 中文结论

九个补充主机有 43 份历史全月报表，逐日合计与月总数相符。它们涉及已知排名、关联主域、统计登记在上级域，以及语言差异。11 月按网站计，V37 达标 2/9，V40 实验达标 3/9。全部月份按站月计则分别为 13/43、12/43。只有两个旧首页出现备案标记，未向工信部核验。另两组裸域和 www 共用首页的 28 份月报没有计分。

加入本月以前可见的公开议题引用，原 45 站 11 月从 30 个达标增至 31 个。此前 193 个站月只有 11 个估值变化，新增 3 次达标，同时失去 2 次。备案标记组反而从 26/49 降到 25/49，迁移站此前仍为 7/36。补充对照组增加的四次达标全部来自同一个主机。这个结果不足以支持上线。原来的默认估值、盲测分母和 V40 下载包均保持不变。
