# 数据来源与许可

这份清单覆盖默认实验、随包快照和演示数据。在线接口的临时查询结果按各服务的使用条款处理。统计值有不同的时间窗口和计量单位，引用时应保留来源、日期、口径与加工说明。

| 来源与署名 | 本项目的使用方式 | 许可或使用边界 |
| --- | --- | --- |
| [Wikimedia Foundation · Pageviews](https://dumps.wikimedia.org/other/pageviews/readme.html) | 汇总小时转储，用 API 时序训练和回放，保留时间戳与预测值 | Wikimedia Analytics 数据声明为 [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| [Numenta · NAB](https://github.com/numenta/NAB/tree/ea702d75cc2258d9d7dd35ca8e5e2539d71f3140) | 17 条 AWS 序列及标注窗口，用于告警评测 | 保留 [MIT 许可及版权原文](NAB-LICENSE.txt) |
| [Majestic · Majestic Million](https://majestic.com/reports/majestic-million) | 按域名筛选、提取名次与引用子网等列，压缩索引，并生成模型特征 | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| [Google · Chrome UX Report](https://developer.chrome.com/docs/crux/methodology#license) | 通过 [zakird/crux-top-lists 月榜镜像](https://github.com/zakird/crux-top-lists) 获取来源排名分组，按月筛选、聚合、压缩并计算特征 | Google 对 CrUX 数据集标明 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [CISA · .gov 数据](https://github.com/cisagov/dotgov-data/blob/main/LICENSE) | 筛选美国联邦政府域名并关联 DAP | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| [Digital Analytics Program](https://analytics.usa.gov/data/) | 提取主机维度的 30 天浏览量和访问次数，保存提取日期及聚合结果 | 官方提供数据下载并提示抽样限制。未在下载页确认涵盖全部内容的统一再分发许可 |
| [中国政府网站工作年度报表](../data/china/sources.json) | 摘录各门户公布的年度指标，按网站标识码和年度去重并链接原文 | 未对各站原文、徽标或附件作统一授权判断。仓库不打包原始年报文件 |
| [Tranco](https://tranco-list.eu/) | [8PNVV](https://tranco-list.eu/list/8PNVV) 前 5 万排名、历史月榜和按域名匹配的聚合特征 | 榜单含多方数据，保留各自条款。未确认整个榜单具有统一的商业再分发许可 |

## 排名数据的使用边界

Tranco 的作者为 Victor Le Pochat、Tom Van Goethem、Samaneh Tajalizadehkhoob、Maciej Korczyński 和 Wouter Joosen。引用研究时请注明榜单编号、日期及[原始论文](https://doi.org/10.14722/ndss.2019.23386)。

Tranco 的来源说明列有 Cisco Umbrella、Majestic、Farsight、CrUX 和 Cloudflare Radar。其页面对 CrUX 的说明与 Google 当前数据集页面有差异，直接取自 CrUX 的数据和经 Tranco 获取的排名应分别核查。Cloudflare 对 [Radar API 数据](https://developers.cloudflare.com/radar/)标注 [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)。这项限制不能简单套用到整个项目，也不能忽略。

本项目用于研究与作品展示。商业使用、镜像或批量再分发前，请核对具体版本及所需权限。授权范围不明确时，先取得许可，或移除相应快照及依赖它的派生产物，使用获授权的数据重新构建。免费访问本身不授予再分发权。

## 更新与复现

- 来源版本及数据切分见 [config.toml](../config.toml) 和[实验报告](report.md)。历史样本使用原始日期，线上新数据单独保存在部署数据库。
- 生成榜单的脚本见 [update-tranco.py](../live/scripts/update-tranco.py) 与 [update-reference-lists.py](../live/scripts/update-reference-lists.py)。更新快照时一并检查许可、月份、样本覆盖和字段含义。
- 第三方服务的 API 凭据由部署者管理。使用百度统计或 Similarweb 等数据前，应确认拥有对外展示权限。详见[部署说明](../live/README.md)。
