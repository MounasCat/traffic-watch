# This Cute World · 用站主公开累计数检验月前先验

[Ryan4Yin’s public GA4 summaries](https://thiscute.world/statistics/) give a **conditional November 2026 range of 3,749–6,662 pageviews** across six allowed hostnames. A prior calculated from two earlier snapshots stays below 1.8× throughout that range. The URL-only estimate crosses the threshold. This retrospective check covers one publication with historical domains. It contributes no training labels or exact-host benchmark results.

| 两次锁定的估计 | PV | 在条件区间内可能的最小误差 | 最大误差 | 能否确定低于 1.8 倍 |
| --- | ---: | ---: | ---: | --- |
| V36 网址结构估计 | 2,538 | 1.477 倍 | 2.625 倍 | 无法确定 |
| 9 月 20 日至 10 月 30 日的累计增量换算 | 6,154 | 1.000 倍 | 1.642 倍 | 条件成立时可以 |

误差倍数取估计与真实值相除的两个方向中较大者。若实际值恰好处于区间下限，结构估计会更接近。这个案例只能说明先验在给定区间内的最大误差较小。它无法证明某个精确月份的真实误差，也无法推出所有陌生站点的效果。

## 先锁定规则和预测，再读取目标期数据

1. [首次提交](https://github.com/MounasCat/traffic-watch/commit/f7793cc69815857abb2c1294ab57744aa95b76bd)固定了[结构估计](../data/studies/small-lock-cumulative-03.json)与[五次采样的选择规则](../data/studies/thiscute-schedule.json)。结构估计使用 12 月回看时采集的首页和站点地图，不能视作 11 月 1 日当时的线上预测。
2. 只读取 11 月前已发布的两份累计值。[第二次提交](https://github.com/MounasCat/traffic-watch/commit/a5f370e62aaa91d684c789ce8844262618fae3c6)固定了[月前先验](../data/studies/thiscute-prior.json)。在同一采集脚本下，选择月初前最新记录和距其向前 30 天最近的记录，间隔限定为 14 至 60 天。两个采集时刻相隔 57,990 分钟，增加 8,261 PV。按 11 月的 43,200 分钟等速换算，四舍五入得到 6,154。
3. 随后读取后三份文件，复核整个归档。两次锁定都发生在 2026 年 12 月 23 日，回测模拟目标月份前已知的信息。

| 2026 年采集时间，UTC+08 | 累计浏览量 | 用途 |
| --- | ---: | --- |
| [09-20 10:12](https://github.com/ryan4yin/thiscute.world/blob/17034cd5c07276347a2c036ee2a4a11eb2f5c886/data/website_statistics.json) | 421,894 | 月前增量起点 |
| [10-30 16:42](https://github.com/ryan4yin/thiscute.world/blob/d5c16440e62d3159a4e219b0a61543e6218cc6df/data/website_statistics.json) | 430,155 | 月前增量终点，11 月初之前 |
| [11-04 22:18](https://github.com/ryan4yin/thiscute.world/blob/8773666b88c17b5c5edd6e3468ece07d735c9ffc/data/website_statistics.json) | 431,047 | 11 月初之后 |
| [11-23 12:20](https://github.com/ryan4yin/thiscute.world/blob/2cbfd84df610bccc0f1a7d55700ec1d8e71ccbc0/data/website_statistics.json) | 434,796 | 12 月初之前 |
| [12-03 15:53](https://github.com/ryan4yin/thiscute.world/blob/d2cd5320b24f129f904559b939b1a30f17152f7f/data/website_statistics.json) | 436,817 | 12 月初之后 |

## 怎样理解上下界

若统计范围稳定、累计数从未重置或回填，且每次报告完整反映了截至采集时刻的浏览量，整月的增量至少包含 11 月内两次观测间的增量，至多涵盖跨越两个月界的两次观测间的增量。

- 下界为 434,796 − 431,047 = **3,749**。
- 上界为 436,817 − 430,155 = **6,662**。

[站主脚本](https://github.com/ryan4yin/thiscute.world/blob/d2cd5320b24f129f904559b939b1a30f17152f7f/update_statistics.py#L329-L365)查询自 2021-01-01 至执行当天的 GA4 总量。仅取 `total.screenPageViews`。其中 `activeUsers` 统计用户，`trendingThisMonth` 实际采用 90 天文章排行，两者都排除。[主机过滤条件](https://github.com/ryan4yin/thiscute.world/blob/d2cd5320b24f129f904559b939b1a30f17152f7f/update_statistics.py#L58-L87)包含 `thiscute.world`、`writefor.fun`、`ryan4yin.space` 及各自的 www 别名。无法从总量拆出单个主机的 PV。

9 月 20 日至 12 月 3 日的 26 个归档版本中，相邻读数有 8 次持平、17 次上升。核对各版本源码树时，`update_statistics.py` 均指向 Git 对象 `0901aec27f91e483157dbb12c69fef0215b7560d`。这些检查无法排除 GA4 延迟、历史调整或两次采样间的重置。UTC+08 只说明站主写入快照的时钟，GA4 属性时区未知。条件不成立时，上下界也可能失效。该范围不取中点，不填补缺失日，不进入精确整月 PV 统计。

## Offline replay

Run from the project root with Python 3.12. The first command verifies the four study files and recomputes the forecast and interval from five readings. The second prints immutable source URLs beside their SHA-256 cache names. Neither command contacts the publisher.

```sh
python -m traffic_watch.thiscute_bounds
python -m traffic_watch.thiscute_bounds --urls
```

For a full check, place the 26 unmodified JSON files and one copy of the pinned collector in the same directory, each named by its SHA-256 without an extension. Supply that directory to the optional command.

```sh
python -m traffic_watch.thiscute_bounds --cache /path/to/cache
```

This verifies file hashes, the collector and selected Git blob IDs, the five published totals, the capture times and the full sequence for decreases. The collector is read as bytes only. The cache does not contain Git trees. To independently check the collector history, inspect `update_statistics.py` in each commit listed in the [evidence file](../data/studies/thiscute-bounds.json).

Source credit goes to Ryan4Yin / [This Cute World](https://thiscute.world/statistics/). The [publisher’s license notice](https://github.com/ryan4yin/thiscute.world/blob/d2cd5320b24f129f904559b939b1a30f17152f7f/README.md#L78) points to [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). This research note cites selected aggregate facts and calculates new ranges. Upstream scripts, article rankings and original archives stay with the publisher and retain their own terms.
