# V40 · How well does the choice of formula travel?

[中文结果](#中文结果) · [Historical rows](../data/studies/cold-activity-replay.json) · [Predictions before private reports](https://github.com/MounasCat/traffic-watch/commit/3e7b01978bb75d3fd6d11afafcb4a97a7fa1d9b4)

[Explore thresholds in the browser](https://traffic-watch.verdantelm2048.chatgpt.site/en/blind?via=github#replay) · [交互回放](https://traffic-watch.verdantelm2048.chatgpt.site/blind?via=github#replay)

**Two successes had just one pageview to spare.** V40's research comparison put 30 of 45 known sites below a factor of 1.8. Repeating model selection with a whole collection source withheld reduced the number to 24. These answer different questions. The first evaluates one chosen formula. The second asks how well choosing a formula on other sources can work. We have no verified outcome yet for the private-report invitations.

## What the new formula sees

Use the same robots rules, homepage, sitemap, snapshot month and 36 calibration sites as V37. The [new five inputs](../traffic_watch/cold_activity.py) use an inventory proxy that adds homepage paths to translation-adjusted map volume. It can count the same page twice. A missing map remains missing. Retain map breadth and internal navigation. Add one pseudocount to V38's weighted outbound domains. Take the larger of two date features calculated from the same visible timestamps, using capped age in 30-day units and recent date mass. This limits double counting. It does not turn a date into a visit. Leave the sparse model, peer minimum, robust fit and abstentions unchanged.

Run `python traffic-watch-url-v40.pyz your-domain.org --activity-check --en` on a public host. The primary remains V37. The optional `activityCheck` needs no extra network traffic or account. Only the primary is scored by the offline checker. The HTTP and MCP snapshots also expose a separate `activity` field for 169 previously estimated invitations.

## One model, several checks

All rows target November 2026. One test host is counted once in each row. The first two splits each include the nine later sites. The filing, low-volume and transfer rows overlap. Do not add them. The filing group is based on visible evidence and does not establish registration or private analytics. The low-volume group is defined by the observed count, which the estimator never uses to classify an unknown website.

| Split | V37 hits | V38 hits | V40 hits | V40 median | V40 P90 | V40 at least 5× |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hold out one domain, then add transfer | 27/45 | 28/45 | 30/45 | 1.4335× | 5.0266× | 5 |
| Hold out the collection source, then add transfer | 26/45 | 26/45 | 27/45 | 1.4880× | 4.9636× | 5 |
| Visible filing, domain split | 5/9 | 5/9 | 6/9 | 1.4832× | 2.8478× | 0 |
| Below 1,000 observed PV, domain split | 14/21 | 14/21 | 16/21 | 1.4262× | 3.4777× | 1 |
| Nine later sites only | 4/9 | 4/9 | 6/9 | 1.7973× | 4.8188× | 1 |

For each returned point, divide the larger count by the smaller. Quantiles interpolate log errors. Of 45 eligible sites the two main splits returned 44 and 42 estimates. Abstentions stay in hit denominators. A hit requires `5 × larger < 9 × smaller` on the displayed integers. The V40 intervals covered 39/44 and 38/42 points. These are reference intervals without a coverage guarantee. V38 had smaller P90s of 4.5821× and 4.4510×, with only three and two errors of at least fivefold. V40's largest transfer error was about 10.91×.

| Later site | V40 estimate | PV | Factor | Estimate that would miss |
| --- | ---: | ---: | ---: | ---: |
| blog.7003410.xyz | 399 | 718 | 1.79950× | 398 |
| cxhello.top | 532 | 296 | 1.79730× | 533 |

Tightening the threshold to 1.79 changes V40's 6/9 transfer result to 4/9, and the 30/45 and 27/45 results to 28/45 and 25/45. Changing all estimates by the same +1 PV or −1 PV would drop the transfer count by one. Neither site's hit depends on rounding the unrounded model to whole PV. Retain both cases, even when discussing tiny margins.

## Testing the selection procedure

All 45 outcomes were visible during research. We examined date and link variants, loss settings, publisher activity and several external signals. The last structural screen alone compared **72 combinations**. There were nine date transformations, four map and link treatments and two choices for representing date effects. The fixed candidate is `max / add / same`. It cannot establish a gain on new sites.

[The nested check](../traffic_watch/cold_selection.py) holds out a whole source before choosing a formula. Among the remaining sources it holds out each in turn for inner validation. Choose by total strict hits, then mean absolute log error, then a fixed grid order. Only the 31 development sites whose features can change enter selection. Give the five sparse peers their original treatment. The eight later non-sparse sites use a single formula chosen without any transfer cases. The ninth uses the original sparse rule.

| Nested result | Points | Hits | Median | P90 |
| --- | ---: | ---: | ---: | ---: |
| Development by source plus transfer | 42/45 | 24/45 | 1.4995× | 4.7850× |
| Transfer only | 9/9 | 3/9 | 1.9564× | 4.4540× |

The inner search chose different rules for each source. This is a stress test for selection bias. The grid itself was designed after seeing the sites. The independent-source problem remains open. Another screen on the old 45 sites matched public project or profile links back to 28 homepages. Adding current public star or follower counts did not consistently improve source-held-out hits. They would add network cost and a time mismatch. No identity, link list or popularity feed is bundled with the estimator.

## 中文结果

V40 研究值与原估值读取同一批页面。对有日期、归档或普通导航的页面，调整内容规模、外链权重和日期权重。保留原先的稀疏组与拒估规则。单独运行 `python traffic-watch-url-v40.pyz 域名 --activity-check` 即可查看，不会增加网络请求。

| 已有样本 | V37 | V38 | V40 研究值 | V40 误差中位数 | V40 P90 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 逐站留出加迁移 | 27/45 | 28/45 | 30/45 | 1.4335 倍 | 5.0266 倍 |
| 整批来源留出加迁移 | 26/45 | 26/45 | 27/45 | 1.4880 倍 | 4.9636 倍 |
| 有备案标记 | 5/9 | 5/9 | 6/9 | 1.4832 倍 | 2.8478 倍 |
| 实测不足 1,000 PV | 14/21 | 14/21 | 16/21 | 1.4262 倍 | 3.4777 倍 |
| 其中 9 个迁移站 | 4/9 | 4/9 | 6/9 | 1.7973 倍 | 4.8188 倍 |

分组互有重叠。两个主分组可估 44 站和 42 站，拒估也保留在分母中。V40 两组各有 5 站误差至少 5 倍，V38 分别为 3 站和 2 站。迁移组有两例距边界仅 1 PV。若要求严格小于 1.79 倍，迁移命中从 6/9 降为 4/9。

**为什么仍用 V37 作为正式核对值？** 选公式时已经看过这些站的答案。最后一轮就比较了 72 种组合。把整批来源先留出，再在其他来源中选公式、重拟合和预测，结果仅 24/45 达标，其中迁移站 3/9。候选集合本身也受旧数据启发，这次检查仍是回放。177 个待核验主机中，169 个已单独锁定 V40 研究值，8 个保留拒估。尚无合格私有报表，不计算其命中率。

[Public code citations](v40-citations.md) gave mixed results when the number of search matches changed. [中文对照](v40-citations.md#中文结果)另列直接调整与部分调整。

## Reproduction

~~~sh
python -m traffic_watch.cold_activity_study
python -m traffic_watch.cold_selection
python -m unittest discover -s tests -p 'test_cold_activity.py'
~~~
