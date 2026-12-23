# Legado 分支索引的计数器增量区间

这组资料只检验 URL 模型的覆盖边界。V36 对 `legado.erchuang.online` 弃答，保留在补充组，不能记作零，也不能用表中数据替代精确的全站月 PV。

| 2026 年自然月 | 观测日数 | 快照数 | 校正后增量下界 | 校正后增量上界 |
| --- | ---: | ---: | ---: | ---: |
| 9 月 | 30/30 | 163 | 27,622 | 28,021 |
| 10 月 | 21/31 | 88 | 19,790 | 20,274 |
| 11 月 | 28/30 | 76 | 25,149 | 26,625 |

## 统计口径

[站主说明](https://github.com/CCSSNE/legado-wiki/blob/3a398202b545edf2d6c3b4cee2845466f1f05484/README.md)将 EdgeOne 列为国内站，另有 GitHub Pages 镜像。未核实运营主体所在地。[采集脚本](https://github.com/CCSSNE/legado-wiki/blob/3a398202b545edf2d6c3b4cee2845466f1f05484/scripts/update-stats.mjs)把国内站 URL 用于请求来源，提取 `site_pv`，采集后按 `Asia/Shanghai` 记录到分钟。每次自动查询也可能增加一次站点浏览量，依[页面展示公式](https://github.com/CCSSNE/legado-wiki/blob/3a398202b545edf2d6c3b4cee2845466f1f05484/index.html)使用 `edgeone.pv - runs`。未采用两站合计、单页计数、会话或 UV。

[站主归档](https://github.com/CCSSNE/legado-wiki/blob/3a398202b545edf2d6c3b4cee2845466f1f05484/data/stats.json)中 503 条记录按时间有序，查询序号 2 到 504 连续，校正值未出现下降。11 月 1 日和 18 日缺测。11 月起点两侧最近的校正读数为 10 月 25 日 07:19 的 58,957 和 11 月 2 日 14:16 的 59,247。终点两侧为 11 月 30 日 19:44 的 84,396 和 12 月 2 日 05:16 的 85,582。下界取 84,396 − 59,247，上界取 85,582 − 58,957。缺失日不补零，月初月末不作插值。

这些边界只在校正序列连续单调、查询增量和记录一一对应、采集时间未错跨月时成立。缺测期间可能有重置，查询已计数但写入失败也会污染校正结果。站主说明涉及双站计数，归档无法独立证明后台按完整主机隔离。11 月源码中的首页载入统计脚本，[备份状态页](https://github.com/CCSSNE/legado-wiki/blob/3a398202b545edf2d6c3b4cee2845466f1f05484/backup-status.html)没有载入该脚本。无法据此推断所有独立访客的行为或全站真实流量。

## 复验

使用 Python 3.10 或更新版本。离线模式验证清单 SHA-256、八条边界读数和算术。联网模式只访问固定提交的 GitHub 原始文件，检查五份聚合归档的前缀、采集脚本和两张页面。不会打开被测网站、执行脚本或调用自增计数接口。

```sh
python -m traffic_watch.legado_bounds
python -m traffic_watch.legado_bounds --download
```

资料源截至 2026-12-02。未找到单独的上游授权文件，仅列出核验所需的少量统计事实、派生区间与来源摘要。上游页面、程序和完整数据归原权利人所有。
