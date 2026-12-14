# 流量观察 · Traffic Watch

输入网址，查看哪些来源披露了访问数据、数据覆盖哪段时间，以及一段流量变化是否值得关注。项目包含在线查询服务、PySpark 数据管道、跨站浏览量估算与时间序列异常检测。

[在线体验](https://traffic-watch-status.workspace-039557.chatgpt.site/) · [网站对比](https://traffic-watch-status.workspace-039557.chatgpt.site/#compare) · [模型评测](https://traffic-watch-status.workspace-039557.chatgpt.site/#models) · [架构](docs/architecture.md) · [贡献指南](CONTRIBUTING.md)

![流量观察首页，展示网址查询入口和两种统计周期的浏览量示例](docs/images/overview.jpg)

## 试试这三个查询

| 示例 | 可以验证什么 |
| --- | --- |
| [中文维基百科](https://traffic-watch-status.workspace-039557.chatgpt.site/lookup/zh.wikipedia.org) | 按小时查看实测 PV，在曲线上查阅读数和异常区间 |
| [苏州市政府](https://traffic-watch-status.workspace-039557.chatgpt.site/lookup/www.suzhou.gov.cn) | 对照[原始年报](https://www.suzhou.gov.cn/szsrmzf/zfgzndbb/202601/d02eb709dbbe4bba91441d2905e866f2.shtml)核实 2025 年的 19,519,093 次页面浏览 |
| [苏州大学](https://traffic-watch-status.workspace-039557.chatgpt.site/lookup/www.suda.edu.cn) | 检查可用的排名与参考信号，了解信息不足时如何展示同类网站的分布 |

每个结果都标注来源、统计对象和时间范围。排名、引用、下载量和真实浏览量分开显示。公开信息有限时，模型会标注估算口径与不确定性。站点所有者也可通过 DNS 验证后接入自己的页面计数。详见[数据源和部署说明](live/README.md)。

## 在本机启动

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

打开 [127.0.0.1:3001](http://127.0.0.1:3001/) 切换模型、阈值和告警窗口。使用带回放数据的源码包时，可直接执行 `python -m traffic_watch serve --port 3001`。Git 仓库不包含生成的回放序列。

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
