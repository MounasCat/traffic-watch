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
| 跨站估算 | 33 个排名可用的政务站按根域留一，多源模型的中位误差倍数从基线的 1.702 降至 1.547。[验证设计](docs/china.md) |
| 在线服务 | Cloudflare Worker 与 D1 提供网页和 MCP 查询，共用服务端请求额度。定时任务通过数据库领取批次，避免重复更新。[系统架构](docs/architecture.md) |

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
| 没有历史流量时能否估算年度 PV | 国内政务站中有排名覆盖的 33 站，按根域留一 | 仅排名 Huber 的中位误差倍数为 1.702，多源 Huber 为 1.547 |

WAPE 衡量已有时序数据的预测表现。跨站估算使用独立的留出实验，年度政务站结果不能直接用于推断高校最近 30 天的流量。详见[完整实验报告](docs/report.md)、[国内年报评测](docs/china.md)和[逐站留出结果](data/china/holdouts.json)。

## 项目导航

| 目录 | 内容 |
| --- | --- |
| [live/](live/) | 在线前端、Cloudflare Worker、D1 迁移、数据源与站内时钟 |
| [traffic_watch/](traffic_watch/) | 数据抓取、Spark 聚合、时间序列模型和离线评测 |
| [web/](web/) | 独立的回放看板，使用[回放数据契约](docs/replay-schema.md) |
| [data/china/](data/china/) | 234 个门户的 674 条固定年度样本、元数据与实验输出 |
| [tests/](tests/) · [live/test/](live/test/) · [scripts/](scripts/) | Python 与 JavaScript 测试、烟测和发布工具 |

公开站点由绑定的云任务在北京时间每天 10 点发起检查。独立部署支持原生定时事件。可以通过[更新状态](https://traffic-watch-status.workspace-039557.chatgpt.site/api/updates/status)核对触发方式和数据日期。新增年报写入线上数据库，固定评测样本保持不变。

## 数据与复现

默认实验由 [config.toml](config.toml) 固定数据日期、NAB 提交、模型和校准分位数。评测数据来自 [Wikimedia Pageviews](https://dumps.wikimedia.org/other/pageviews/readme.html)、[NAB](https://github.com/numenta/NAB/tree/ea702d75cc2258d9d7dd35ca8e5e2539d71f3140)、[美国 DAP](https://analytics.usa.gov/data/) 和[中国政府网站公开年报](data/china/sources.json)。数据使用遵循各来源的许可与要求，仓库保留 [NAB 许可](docs/NAB-LICENSE.txt)。


## 贡献与使用

- [贡献指南](CONTRIBUTING.md)包含开发环境、测试和发布步骤。安全问题请通过[私密渠道](SECURITY.md)报告。
- 项目公开供技术评审与展示，作者保留原创部分的权利。详见[著作权说明](COPYRIGHT.md)。
- 榜单、年报与第三方数据适用各自的条款。复用前请查阅[数据来源与许可](docs/data-sources.md)，尤其注意涉及非商业用途的限制。
