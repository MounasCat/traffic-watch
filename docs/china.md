# 中国政府门户年度浏览量实验

[年报查询](https://traffic-watch-status.workspace-039557.chatgpt.site/#annual) · [模型评测](https://traffic-watch-status.workspace-039557.chatgpt.site/#models) · [苏州市政府](https://traffic-watch-status.workspace-039557.chatgpt.site/lookup/www.suzhou.gov.cn)

## 数据口径与边界

按[国务院办公厅《政府网站工作年度报表》填表说明](https://www.gov.cn/zhengce/content/2018-01/22/content_5259190.htm)第 8、9 项，独立用户访问总量按天去重，网站总访问量为页面浏览量 PV，同一用户访问同一页面可重复计数。门户、部门子站和高校各有独立口径。本批年报仅供对应门户全年使用，不能据此推断任意连续 30 天的流量。

本次从公开政府门户和年报专栏独立采集，2017 至 2025 年共 674 条，按政府网站标识码计 234 个门户，涉及 18 个省级地区。按标识码行政区划部分粗分，省级 2 个、地市级 43 个、区县级 189 个。未达到原规划 30、200、500 个门户或 3,000 至 6,000 条记录。省级地区数指样本涉及的地区数。云南、宁夏、新疆合计 465 条。来源分布、动态页面、无法访问的链接、扫描件和选择条件限制代表性。不上报的站点和缺失年份不按零处理。

采集器按政府域名限定来源，读取 HTML 和文字型 PDF 第一页，规范化空格、全半角和表格顺序。检查年份、主机、门户类型、网站标识码、单一报表与 0 < UV ≤ PV，同站年度冲突值剔除。未经逐份人工审计。保留每个原始链接和内容 SHA-256。界面仅合并 www 与对应裸域。变更过主机的站点在界面分开呈现，跨年实验按相同标识码追踪。

## 2025 年能否用公开特征估算年度 PV

2025 年有 191 个门户。使用 [Tranco](https://tranco-list.eu/) 12 个月末的百万榜单，33 个门户至少有 6 次同名根域排名。根域排名仍可能包含未计入年报的其他子站，不向区政府子域转配市级排名。只有 1 个门户在 [CrUX 月度前百万来源](https://github.com/zakird/crux-top-lists) 有覆盖，无法单独评价 Chrome 热度的效果。Tranco 本身也综合了多种信号。没有把其他年份的外链快照回填进 2025 年。

每个域名里所有站点同时留出，33 站逐根域留一，全部 191 站用 GroupKFold 五折。地区实验逐个留出省级地区。各模型在相同测试集比较，对数目标，预测限于训练集范围。Huber 标准化仅在训练集拟合。排名基线用可见月份名次中位数取对数，多源模型增加有排名的月数、CrUX 最佳分组与覆盖月数、按标识码推算的行政层级。缺失名次用 1,000,001 作为哨兵。行政层级需要额外的门户元数据。仅回顾分析增加当年发布量，不把年报 UV、PV 或其他目标站浏览统计当作公开输入。

| 模型 | 排名覆盖组跨站 | 排名覆盖组跨地区 | 全部跨站 | 全部跨地区 |
|---|---:|---:|---:|---:|
| 仅排名 Huber | 1.702 | 1.870 | 1.927 | 1.980 |
| 多源 Huber | 1.547 | 1.555 | 1.834 | 1.927 |
| 随机森林 | 1.710 | 1.895 | 1.753 | 1.840 |
| XGBoost | 1.572 | 1.699 | 1.768 | 1.840 |
| LightGBM | 1.895 | 1.967 | 1.807 | 1.805 |
| CatBoost | 1.675 | 1.714 | 1.718 | 1.822 |
| 多源 Huber 加当年发布量 | 1.490 | 1.525 | 1.699 | 1.744 |

表内为中位误差倍数。每站先取估算和实测中较大值除以较小值，再取中位数。33 站中多源 Huber 有 20 站更准，误差在两倍以内的比例从 63.64% 升至 75.76%，中位绝对百分比误差从 45.72% 降至 35.36%。按相同站点成对重抽样 5,000 次，中位误差倍数之比的 95% 百分位区间为 0.697 到 1.103。区间包含 1。折间训练集重叠、地区相关和多次探索都限制了推断力度。不能据此承诺稳定改善或将结果推广到其他类型网站。

[苏州市政府 2025 年报](https://www.suzhou.gov.cn/szsrmzf/zfgzndbb/202601/d02eb709dbbe4bba91441d2905e866f2.shtml)为 19,519,093 PV。留出该站后仅排名估算 27,278,974，多源估算 33,078,973。这个站多源方法误差更大。公开查询优先显示官方值。实验模型只展示留出结果，尚未据此给未验证的网站发布年度点估计。

## 跨年预测

2019 至 2025 年按年度滚动回测，仅保留有上年记录的门户。每次训练只使用目标年之前的转移，至少 15 条。比较沿用上年值、该站所有更早年度的均值，以及用上年 PV、历史均值、行政层级和上年发布量回归对数增长率的 Huber 模型，预测对数增长率限制在正负 1 内。共 376 个站点年度组合，中位误差倍数依次为 1.340、1.529、1.375。上年值在此批表现最好。回测按报表所属年度切分，假定上年年报已经发布，未模拟每个站点具体的发布日期。

## 复现与扩展

使用 Python 3.12、Java 17 或更高版本。完整模型依赖见 requirements-annual.txt。复现实验无需网络取数。先安装依赖，再在项目根目录执行以下命令。

```bash
python -m pip install -r requirements-annual.txt
python -m traffic_watch.cn_warehouse data/china
python -m traffic_watch.cn_benchmark data/china live/src/data --full
python -m unittest discover -s tests
cd live
npm ci
npm test
npm run build
```

data/china 保留 reports.json、sources.json、年度 CSV、通过 PySpark 读写核对的 annual.parquet、signals.json 和分实验逐站留出值 holdouts.json。signals.json 的 months 字段列出每个榜单日期与 ID。ranks 的每个根域分别含 12 个 Tranco 名次与 12 个 CrUX 分组，按月份排列。原始 HTML、PDF 和全球原始榜单不在包内。离线评测取 JSON 快照，与 Parquet 同源。精简环境安装 requirements.txt 后省略 --full 可运行基础对照，写入其他输出目录避免覆盖完整模型结果。

可选的在线复采需要 pdftotext（Poppler）。上游内容会变化，建议先写入新路径，比较摘要、冲突记录和数量，核对后再更新快照。索引样本提供新增入口，覆盖范围小于已整理的来源清单。

```bash
python -m traffic_watch.cn_reports data/china/sources.json data/raw/government data/recheck/reports.json
python -m traffic_watch.cn_reports data/china/indexes.json data/raw/government data/recheck/discovered.json --indexes
python -m traffic_watch.cn_rank data/raw/ranks-2025 data/recheck/signals.json --fetch
```
