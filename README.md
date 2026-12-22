# 流量观察 · Traffic Watch

输入网址，查看公开流量、变化趋势和数据出处。每条结果都说明测量对象、统计周期和数据来源。没有实测浏览量时，看板会单独标注估算范围，或只展示可核实的参考指标。

[在线体验](https://traffic-watch-status.workspace-039557.chatgpt.site/) · [网站对比](https://traffic-watch-status.workspace-039557.chatgpt.site/#compare) · [模型评测](https://traffic-watch-status.workspace-039557.chatgpt.site/#models) · [实验报告](docs/report.md) · [最新发布包](https://github.com/MounasCat/traffic-watch/releases/latest)

![CI](https://github.com/MounasCat/traffic-watch/actions/workflows/ci.yml/badge.svg?branch=main)

![流量观察首页，展示网址查询入口和两种统计周期的浏览量示例](docs/images/overview.jpg)

## 项目速览

| 方向 | 设计与验证 |
| --- | --- |
| 数据工程 | PySpark 聚合约 4,187 万行小时记录，按日期分区写入 Parquet。[处理管道](traffic_watch/pipeline.py) |
| 机器学习 | 6 个维基站点的逐小时预测，按时间留出测试集，流量加权 WAPE 为 2.94%。[预测与异常检测](traffic_watch/detector.py) |
| 跨站估算 | 42 个排名可用的政府门户按根域留一，多源模型的中位误差倍数从基线的 1.821 降至 1.659。[验证设计](docs/china.md) |
| 在线服务 | Cloudflare Worker 与 D1 提供网页和 MCP 查询，共用服务端请求额度。定时任务通过数据库领取批次，避免重复更新。[系统架构](docs/architecture.md) |

## 新增评测

- **县区门户的年度浏览量**。新增 58 份政府网站年报，29 站改用官方实测。已有上年数据时，用同地市其他县区的同期增速校正，2025 年 111 站的中位误差从 1.737 倍降到 1.269 倍。另收录的 13 站从 1.308 倍降到 1.289 倍，改善有限。[查看适用条件和分组结果](docs/domestic.md#用同城网站的增速补齐年报)

- **同类产品对照**。30 个法国样本站中 18 个能取得同月 Semrush 报告。项目估值与外部估值取几何平均后，中位误差从 1.502 降到 1.254 倍，低于 1.8 倍的仍为 14 站。另复算 86 站的 Similarweb 访问次数。[方法、误差和同向偏差](docs/provider-study.md)

- **全站自然月 PV**。13 个中文网站共 79 个站月，另有 2 家企业的 11 条历史月报。用首页内链与站点地图回看 11 月，12 站逐站留出的中位误差从 2.173 降至 1.580 倍，误差低于 1.8 倍的站数从 5 增至 9。页面采集晚于目标月，其中 8 站符合试算范围。高校样本来自学生社区。离线版可查 hoa.moe、pengs.top、blog.diqigan.cn。[方法、反例与逐站核对](docs/monthly.md)

- **国内网站与中文社区回测**。19 个公开社区可查主题浏览和活跃账号。14 站有两批公开计数，校正后的新主题累计浏览中位误差为 1.208 倍。另按学年核对 3 所高校，按渠道核对凤凰网历史日均 PV。不能据此保证普通网站的月度 PV 精度。[查看回测与反例](docs/cn-sites.md)

- **国内高校与商业网站披露**。收录 23 个域名及分站的 90 条记录，保留原文、日期和渠道。对同站同口径的 5 次访客换算做历史核对，中位误差与沿用上年 PV 持平，均为 1.176 倍。[查看逐期结果与限制](docs/disclosures.md)

- **缺少 Chrome 数据时的验证**。对 216 个国内政务站按地区留出，加入站点规模等信息后，中位误差从仅使用链接排名的 2.300 倍降至 1.826 倍，改善仍有不确定性。另核对 9 份后收录年报，旧版估计有 4 站在两倍以内。查询页支持追溯 2,175 个域名最近上榜的主机。[查看评测、来源与限制](docs/recovery.md)

- **只凭网址估算**。在 64,883 个域名上结合全球与 24 个地区的 Chrome 榜单、Cisco DNS 热度、链接图和排名。法国 171 站和美国 181 站的中位误差分别为 1.319 和 1.630 倍。高校单独展示中国区主站档位。中国高校的月度误差尚未验证。[查看地区回测和适用条件](docs/monthly.md#排名较完整的网站)

- **1 天、7 天和 30 天预测**。在 74 个留出语种的 164 个 Wikimedia 站点上逐期检验。稳健加权的 30 天中位误差从沿用上期的 1.423 倍降至 1.383 倍。旧模型在共同样本的流量加权误差更低。模型评测页可粘贴连续日 PV 试算。[方法、局限与复现](docs/horizons.md)

- **小样本模型与区域校正**。实测 TabICLv2、CatBoost、中位数回归与集成方法。77 个固定留出县区站在有三个当地参考站时，中位误差从 2.078 倍降至 1.389 倍。640 个捷克计数器用于次日预测，浏览器可用三天访问次数和 PV 试算。只验证了一个目标日。[条件、误差和重训方法](docs/precision.md)

- **同城年报较少时的校准**。对相同 77 个目标站逐步揭示 1、2、3 份参考年报。学习权重的中位误差分别为 1.729、1.616、1.475 倍。三份参考时沿用原方法更准。[实验与局限](docs/transfer.md)

- **国内网站分类与年度估算**。按主机匹配 2,286 条目录分类，优先采用官方披露。新增 25 份政务年报，2025 年实测增至 508 站。216 个符合查询条件的门户按省留出，中位误差为 2.066 倍，单排名为 2.300 倍，尚不能确认稳定领先。另有 8 个新站可核对固定预测。[方法与复现](docs/domestic.md)

- **跨行业迁移与预测区间**。新增 269 份法国 ACPM 网站月度测量和 651 份捷克 TOPlist 日内观测。对 171 个法国单域名网站逐站留出，同类数据训练的模型中位误差为 1.569 倍。目标网站的访问次数、历史流量和浏览量都不参与这项估算。[设计、局限与复现](docs/sector-study.md)

- **没有历史浏览量时的公开指标**。比较 483 个国内政务网站和 395 个美国联邦根域。用 805 对相邻年度记录回测上年发文量，单列历史 PV 对照、极端误差与缺失情况。[实验设计、结果与离线报告生成方法](docs/signal-study.md)

- **国内网站年报**。收录 306 个门户与 360 个部门网站的 2,136 条年报。对 245 个部门网站逐地区留出，分行业模型的中位误差为 3.001 倍，仍不足以提供可靠的单站预测。另收录 13 所高校的 54 条披露，保留各校原始单位和来源页码。[数据与实验](docs/china.md)

- **公开信号推算同期浏览量**。在相同的 184 个美国联邦根域上比较单月与三个月信号，中位误差从 1.861 倍降至 1.771 倍。90 分位误差仍达 12.549 倍，跨行业应用只能作粗略参考。
- **用历史数据预测未来 30 天**。新增 7 类 Wikimedia 项目、802 个站点和 840,864 条逐日观测。8,618 个留出窗口中，按流量分档的模型把 WAPE 从 5.10% 降至 4.41%，中位绝对百分比误差约 34.54%。两种指标反映不同的站点权重。
- **已知访问次数换算 PV**。可区分单一主机和整个根域。单主机按规模平滑的换算模型使用 9,343 个 DAP 主机，按 566 个根域分组验证。

见[评测、边界和复现步骤](docs/traffic-models.md)。以上结果对应当前源码中的固定快照。文首在线体验链接指向已部署版本，开发中的变化可在本机运行后通过 `/#models` 查看。

## 试试这三个查询

| 示例 | 可以验证什么 |
| --- | --- |
| [中文维基百科](https://traffic-watch-status.workspace-039557.chatgpt.site/lookup/zh.wikipedia.org) | 按小时查看实测 PV，在曲线上查阅读数和异常区间 |
| [苏州市政府](https://traffic-watch-status.workspace-039557.chatgpt.site/lookup/www.suzhou.gov.cn) | 对照[原始年报](https://www.suzhou.gov.cn/szsrmzf/zfgzndbb/202601/d02eb709dbbe4bba91441d2905e866f2.shtml)核实 2025 年的 19,519,093 次页面浏览 |
| [苏州大学](https://traffic-watch-status.workspace-039557.chatgpt.site/lookup/www.suda.edu.cn) | 检查可用的排名与参考信号，了解信息不足时如何展示同类网站的分布 |

每个结果都标注来源、统计对象和时间范围。排名、引用、下载量和真实浏览量分开显示。公开信息有限时，模型会标注估算口径与不确定性。站点所有者也可通过 DNS 验证后接入自己的页面计数。详见[数据源和部署说明](live/README.md)。

## 在本机启动

只想体验模型回放时，可下载[最新发布版](https://github.com/MounasCat/traffic-watch/releases/latest)中名为 `traffic-watch-v*.zip` 的附件。解压后在项目根目录运行 `python -m traffic_watch serve --port 3001`，用 Python 3.12 标准库即可启动。GitHub 自动生成的 Source code 压缩包不含回放文件。

**在线查询服务**使用 Node.js 24.5+。在仓库根目录安装在线版依赖后运行开发服务器。

```sh
npm --prefix live ci
npm run dev
```

访问 [127.0.0.1:3000](http://127.0.0.1:3000/)。基本查询无需配置密钥，实际结果受上游覆盖范围与限流影响。需要在无人访问时自动检查数据，可改用 `npm start` 启动带站内时钟的模式。两个模式使用独立的本地数据库。

**离线实验**使用 Python 3.12 和 Java 21。首次运行需要下载约 356 MB 的 Wikimedia 转储和 NAB 数据。先关闭占用 3000 端口的在线服务，或指定其他端口。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m traffic_watch run
.venv/bin/python -m traffic_watch serve --port 3001
```

打开 [127.0.0.1:3001](http://127.0.0.1:3001/) 切换模型、阈值和告警窗口。

## 实验结果

| 问题 | 验证设计 | 结果 |
| --- | --- | --- |
| 小时转储的处理规模 | 6 个小时文件，PySpark 本地 4 线程聚合 | 41,865,224 行聚合为 11,096 行，覆盖 1,948 个站点代码 |
| 有历史流量时能否预测下一小时 | 6 个维基站点，按时间切分，共 3,228 个测试点 | 残差提升的流量加权 WAPE 为 2.94%，普通梯度提升为 3.37% |
| 能否减少误报 | NAB 的 17 条 AWS 序列，使用 98% 校准分位数 | 同样检出 11/13 个窗口时，梯度提升将窗外告警段从 466 降至 397，减少 14.8% |
| 没有历史流量时能否估算年度 PV | 国内政务站中有排名覆盖的 42 站，按根域留一 | 仅排名 Huber 的中位误差倍数为 1.821，多源 Huber 为 1.659 |

WAPE 衡量已有时序数据的预测表现。跨站估算使用独立的留出实验，年度政务站结果不能直接用于推断高校最近 30 天的流量。详见[完整实验报告](docs/report.md)、[国内年报评测](docs/china.md)和[逐站留出结果](data/china/holdouts.json)。

## 项目导航

| 目录 | 内容 |
| --- | --- |
| [live/](live/) | 在线前端、Cloudflare Worker、D1 迁移、数据源与站内时钟 |
| [traffic_watch/](traffic_watch/) | 数据抓取、Spark 聚合、时间序列模型和离线评测 |
| [web/](web/) | 独立的回放看板，使用[回放数据契约](docs/replay-schema.md) |
| [data/china/](data/china/) | 666 个政务网站的 2,136 条年度样本、元数据与实验输出 |
| [tests/](tests/) · [live/test/](live/test/) · [scripts/](scripts/) | Python 与 JavaScript 测试、烟测和发布工具 |

公开站点支持每天北京时间 10 点批量更新。[更新部署说明](live/README.md#现有-sites-托管)区分站内时钟、定时脚本和 ChatGPT 任务，只需启用一种。可以通过[更新状态](https://traffic-watch-status.workspace-039557.chatgpt.site/api/updates/status)核对触发方式和数据日期。新增年报写入线上数据库，固定评测样本保持不变。

## 数据与复现

默认实验由 [config.toml](config.toml) 固定数据日期、NAB 提交、模型和校准分位数。评测数据来自 [Wikimedia Pageviews](https://dumps.wikimedia.org/other/pageviews/readme.html)、[NAB](https://github.com/numenta/NAB/tree/ea702d75cc2258d9d7dd35ca8e5e2539d71f3140)、[美国 DAP](https://analytics.usa.gov/data/) 和[中国政府网站公开年报](data/china/sources.json)。数据使用遵循各来源的许可与要求，仓库保留 [NAB 许可](docs/NAB-LICENSE.txt)。


## 贡献与使用

- [贡献指南](CONTRIBUTING.md)包含开发环境、测试和发布步骤。安全问题请通过[私密渠道](SECURITY.md)报告。
- 项目公开供技术评审与展示，作者保留原创部分的权利。详见[著作权说明](COPYRIGHT.md)。
- 榜单、年报与第三方数据适用各自的条款。复用前请查阅[数据来源与许可](docs/data-sources.md)，尤其注意涉及非商业用途的限制。
