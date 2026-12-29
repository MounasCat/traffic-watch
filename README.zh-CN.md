<div align="center">

# Traffic Watch · 流量观察

简体中文 · [English](README.md)

**输入域名，查网站浏览量，看清哪些有公开记录，哪些来自估算。**

[![Checks](https://github.com/MounasCat/traffic-watch/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MounasCat/traffic-watch/actions/workflows/ci.yml)
[![License MIT](https://img.shields.io/badge/code-MIT-24735c)](LICENSE)
[![OpenAPI 3.1](https://img.shields.io/badge/OpenAPI-3.1-3867a6)](live/src/server/openapi.json)
[![GitHub release](https://img.shields.io/github/v/release/MounasCat/traffic-watch)](https://github.com/MounasCat/traffic-watch/releases/latest)

[打开看板](https://traffic-watch.verdantelm2048.chatgpt.site/?lang=zh&via=github) · [核对估值](https://traffic-watch.verdantelm2048.chatgpt.site/blind?via=github) · [快速开始](#快速开始) · [开放接口](#开放接口) · [参与贡献](CONTRIBUTING.md)

</div>

Traffic Watch 是可自托管的网站流量分析工具。它把站主授权统计、公开计数、官方披露和域名信号整理为独立报告，标注统计范围、日期和出处。缺少实测浏览量时，可查看模型参考区间或数据不足的原因。

## 同一套算法，为什么一个差 1.15 倍，另一个差 2,042 倍？

2026 年 11 月，一家个人站公布了 2,018 次浏览，模型估出 2,316 次。另一家软件下载站的站点地图只有 11 个网址，模型只估出 101 次，按该主机汇总的月报却有 206,215 次。

[**在浏览器里核对这两个案例**](https://traffic-watch.verdantelm2048.chatgpt.site/blind?via=github) · [查看锁定记录和原始依据](docs/v40.md#中文说明) · [逐站复核早期 16 站](https://traffic-watch.verdantelm2048.chatgpt.site/benchmark?via=github)

[![同一套算法，一家个人站和一家下载站的月浏览量误差](live/src/blind.jpg)](https://traffic-watch.verdantelm2048.chatgpt.site/blind?via=github)

| 你手上有 | 可以做什么 |
| --- | --- |
| 一个网址 | [查公开记录和估算范围](https://traffic-watch.verdantelm2048.chatgpt.site/?lang=zh&via=github)，按来源、日期与主机核对。 |
| 自己的月报 | [下载离线核对页](https://traffic-watch.verdantelm2048.chatgpt.site/traffic-watch-check-v40.html)。对照 564 条存档，在本地输入整月 PV 或导入 30 天 CSV，未收录和拒估分开显示。 |
| 未收录的小站 | [下载 Python 工具](https://github.com/MounasCat/traffic-watch/releases/download/v42/traffic-watch-url-v42.pyz)，[按说明安装依赖](docs/v40.md#中文说明)，从本机读取允许访问的公开页面和站点地图。 |
| 支持 MCP 的客户端 | [安装离线包](https://github.com/MounasCat/traffic-watch/releases/download/v42/traffic-watch-v42.mcpb)，查询历史月份、批量比较和核对网址估值。[接入说明](docs/mcp.md)列出了 Node.js 24 及以上版本的用法。 |

**欢迎站长参与独立测试。** 177 个国内候选主机中，169 个已锁定估值，8 个拒估。尚未取得合格私有报表。请[先只报公开首页和类型](https://github.com/MounasCat/traffic-watch/issues/23)，等估值留档后再核对，不要公开后台、访客数据或凭据。

[查询指南](https://traffic-watch.verdantelm2048.chatgpt.site/guide) · [批量核验](https://traffic-watch.verdantelm2048.chatgpt.site/lab) · [站点地图实验](docs/v39.md#中文说明) · [文件校验值](https://github.com/MounasCat/traffic-watch/releases/download/v42/SHA256SUMS)


| 你想做什么 | 从这里开始 |
| --- | --- |
| 查一个网站的 PV，核对实际统计对象 | [苏州市政府年报](https://traffic-watch.verdantelm2048.chatgpt.site/lookup/www.suzhou.gov.cn) · [原文](https://www.suzhou.gov.cn/szsrmzf/zfgzndbb/202601/d02eb709dbbe4bba91441d2905e866f2.shtml) |
| 对比网站趋势或检查异常 | [多站对比](https://traffic-watch.verdantelm2048.chatgpt.site/#compare) · [中文维基百科小时数据](https://traffic-watch.verdantelm2048.chatgpt.site/lookup/zh.wikipedia.org) |
| 核对一批网站的估算误差，或用历史 PV 预测下月 | [批量核验](https://traffic-watch.verdantelm2048.chatgpt.site/lab) · [月度预测](https://traffic-watch.verdantelm2048.chatgpt.site/lab#forecast) · [回测示例](docs/v30.md#中文使用说明) |
| 查看月度浏览量、环比、同比和 CSV | [中文维基百科 35 个月](https://traffic-watch.verdantelm2048.chatgpt.site/lookup/zh.wikipedia.org) · [MoE Card 缺月示例](https://traffic-watch.verdantelm2048.chatgpt.site/lookup/www.moecard.app) · [V36 档案](docs/v36.md#中文说明) · [历史接口](docs/v31.md#中文说明) |
| 将数据接入应用或 AI 助手 | [OpenAPI 3.1 规范](live/src/server/openapi.json) · [调用示例](docs/api.md) · [MCP 只读工具](docs/mcp.md) |
| 接入自有站点、设置定时更新 | [Worker 与 D1 部署说明](live/README.md) · [安全边界](SECURITY.md) |
| 验证估算误差与数据成本 | [月度 PV 回测](docs/v32.md#中文说明) · [中文站点](docs/monthly.md) · [同类产品对照](docs/provider-study.md) |

### 中英文入口

[中文看板](https://traffic-watch.verdantelm2048.chatgpt.site/?lang=zh) · [英文看板](https://traffic-watch.verdantelm2048.chatgpt.site/en) · [英文实测](https://traffic-watch.verdantelm2048.chatgpt.site/en/challenge) · [英文指南](https://traffic-watch.verdantelm2048.chatgpt.site/en/guide)

中英文看板共用一套页面和交互，包括流量查询、趋势图、年报、四站对比、关注列表、模型评测和来源目录。首次访问首页时根据浏览器语言显示，页首可切换语言并记住选择。切换时会保留当前公开报告或分享链接中的对比条件。原有的[英文快照查询](https://traffic-watch.verdantelm2048.chatgpt.site/en/check)和[保存的对比](https://traffic-watch.verdantelm2048.chatgpt.site/en/compare)仍可单独打开。

## 快速开始

安装 Node.js 24.5+（24.x）。在仓库根目录运行以下命令，开发服务器会初始化本地 D1 数据库。基础查询不需要密钥。

~~~sh
git clone https://github.com/MounasCat/traffic-watch.git
cd traffic-watch
npm --prefix live ci
npm run dev
~~~

等终端显示 `Ready at` 后，打开[本地看板](http://127.0.0.1:3000/?lang=zh)、[查询指南](http://127.0.0.1:3000/guide)或[英文看板](http://127.0.0.1:3000/en)。查询结果中可用「分享图片」保存带来源和日期的 PNG。另开终端可运行下列示例。线上演示与 GitHub 发布包可能早于当前源码，请以目标服务提供的规范为准。

从当前源码运行 `npm --prefix live run build:check` 可生成六份离线网页。`dist/traffic-watch-check-url.html` 单独打开就能核对全站月报、调整回放门槛。`dist/traffic-watch-check-en.html` 是较早的英文站长自测页。请将它与 `traffic-watch-check.html` 和 `traffic-watch-en.html` 放在同一目录，便于互相跳转。

## 站长实测

[打开站长实测](https://traffic-watch.verdantelm2048.chatgpt.site/challenge)，选「小型博客」。2026 年 11 月的估算是 **3,269 PV**，参考区间为 **524 至 11,862 PV**。换到「公开计数」，你会看到另一个网站的 **2,301 PV**，覆盖裸域和 www。公开计数已有实测来源，不参与预测误差评分。

在线实测会把待查域名发给本站。批量核验一次最多 20 个主机，实际 PV 与日期仅在浏览器内处理。预测下月时需提供上个完整自然月的逐日 PV，预测和历史回测均可在本地运行。想让域名和后台数字都留在本机，可以从[最新发布版](https://github.com/MounasCat/traffic-watch/releases/latest)下载 `traffic-watch-check-v*.zip`，解压后用新版浏览器打开 `traffic-watch-check.html`，无需安装软件。离线批量核验与预测请打开 `traffic-watch-batch.html`，英文版为 `traffic-watch-batch-en.html`。英文域名查询使用同包的 `traffic-watch-en.html`。也可以用上面的命令启动[本地实测页](http://127.0.0.1:3000/challenge)。

先查公开域名，再用相同日期、相同站点范围的后台浏览量（PV）核对估值。请勿填入访客数或访问次数。浏览器在本地计算误差，不会自动上传实际 PV。你可以先查看脱敏摘要，再决定是否分享。

愿意帮忙改进覆盖范围？请先检查工具生成的脱敏摘要，再[自愿提交反馈](https://github.com/MounasCat/traffic-watch/issues/new?template=site-check.yml)。未覆盖的站点只需写类别和页面提示。反馈公开可见，请不要提交域名、后台数字、截图或日志。[查看实测说明](docs/v24.md)

## 开放接口

~~~sh
# 使用固定快照，查询时不请求第三方网站
curl -fsS 'http://127.0.0.1:3000/api/v1/estimates?url=pengs.top'
curl -fsS 'http://127.0.0.1:3000/api/v1/structure?url=ameow.xyz'

# 查流量、来源与时间序列
curl -fsS 'http://127.0.0.1:3000/api/v1/traffic' \
  -H 'Content-Type: application/json' \
  --data '{"url":"www.suzhou.gov.cn","scope":"traffic"}'
~~~

第一个示例返回 2026 年 11 月公开计数 **2,301 PV**，统计范围包含裸域与 www。把域名换成 `blog.diqigan.cn` 会看到估算值和上下界。未覆盖的网站返回不可用原因，程序应保留缺失值。

| 入口 | 用途 |
| --- | --- |
| `GET /api/v1/openapi.json` | 获取服务实际加载的接口规范 |
| `GET · POST /api/v1/estimates` | 查首页对应的实测 PV 或分组估算，区分自然月和滚动 30 天 |
| `POST /api/v1/estimates/batch` | 一次提交 1 至 20 个首页，按来源、模型和统计期分组比较 |
| `GET · POST /api/v1/history` | [查询完整自然月 PV](docs/v31.md#中文说明)，保留统计范围、来源和时区，支持 `month=YYYY-MM` |
| `GET · POST /api/v1/structure` | 输入完整主机名，查询固定月份的结构估值。区分主估值、实验值、未收录和拒估 |
| `GET · POST /api/v1/traffic` | 按来源读取报告、时间序列、排名、年度记录和异常提示 |
| `POST /mcp` | 用 `query_traffic` 查报告，`compare_pageviews` 批量比较，`monthly_pageviews` 查自然月，`estimate_from_structure` 查存档里的网址估值 |

[接口文档](docs/api.md)说明了输入限制、错误码和重试。网页、v1 和 MCP 共享查询额度，批量按主机去重后扣费。私有清单可以用[本地命令](docs/v29.md#中文用法)离线处理，最多 1,000 行，支持 JSON 和 CSV。旧版 `/api/traffic` 仍可使用。需要定时检查数据时用 `npm start`，它与 `npm run dev` 使用独立的本地数据库。

## 估算有多准

**[V42 配对回测](docs/v42.md#中文)**。在核对页展开 45 站回放，选择“隐藏目标地图”，再选择“原本无地图”。可以逐项比较首页、文章数、公开引用和组合估值，查看哪些改善能在真实缺地图的站点上复现。

**[V41 无地图小站实验](docs/v41.md#中文)**。在本地加 `--inventory-check`，只读取同一份首页里的文章规模。人为隐藏地图时，45 站中误差低于 1.8 倍的从 14 个增加到 16 个。原本没有可用地图的 6 站，两种方法都命中 3 个。

**[V40 研究结果](docs/v40-activity.md#中文结果)**。在看过答案的 45 个旧站上试过多种公式，选出的公式有 30 站误差严格低于 1.8 倍，5 站误差至少 5 倍。把整批来源先留出，再从其余来源中选择公式，命中为 24/45。新公式单列为研究值，继续用 V37 主估值核对。[调整门槛，逐组比较](https://traffic-watch.verdantelm2048.chatgpt.site/blind?via=github#replay)。

[换一个月份还准吗？](https://traffic-watch.verdantelm2048.chatgpt.site/stability?via=github) 38 个站有多月实测，其中 13 个站的流量变化使固定日均值无法在每个月都达到 1.8 倍以内的目标。另查 16 条公开线索，未取得符合规则的新月报。[复核计算方法](docs/v40-validation.md#跨月核对)。

**V36 回测**用初版网页结构模型估算 16 个新站，5 个误差低于 1.8 倍。另有 4 个站提前锁定了完整的网址识别流程，允许自动查找公开上月计数。其中 3 个达标，剩下 1 个偏差达 12.28 倍。[对比同一批四站](https://traffic-watch.verdantelm2048.chatgpt.site/benchmark?method=automatic&paired=1&via=github) · [查看样本、修复记录和局限](docs/v36.md#中文说明)

[低活跃小站补测](docs/v36-validation.md#中文补测结果)记录了 19 个缺日站的偏差和一个中文校园 Wiki 的 42 个月历史。命令行将缺日记录单列，原四站盲测成绩保持不变。另见[某一周流量突增会怎样影响估算](docs/v36-weeks.md#中文说明)。

2026 年 11 月回测中，误差倍数等于估值与实测值中较大的数除以较小的数。误差严格小于 1.8 倍才算达标。

| 样本 | 能提供估值的站点 | 达标站点 |
| --- | --- | --- |
| 法国出版站，按域名五折回测 | 171 站中有 161 站符合网页展示条件 | 142 站 |
| 中文小站，逐站留出 | 12 站中有 8 站可用站点地图试算 | 8 站 |
| 新增中文站，整组留出 | 12 站中有 9 站可用站点地图试算 | 2 站 |
| [V36 初版结构模型](docs/v36.md#中文说明) | 16 个新站全部有估算 | 5 站 |
| [其中提前锁定完整网址流程的站点](https://traffic-watch.verdantelm2048.chatgpt.site/benchmark?method=automatic&paired=1&via=github) | 4 站，含自动发现的上月数据 | 3 站 |

[V32 出版站模型](docs/v32.md#中文说明)在同一组 161 站上的中位误差从 1.280 倍降到 1.254 倍，P90 从 1.918 倍降到 1.861 倍。把该模型直接用于美国联邦网站，达标数由 92 降为 90，说明行业差异仍会影响结果。美国情景继续使用单独校准的模型。

原有中文小站按全部样本计算为 **8/12**，独立新站只有 **2/12**。候选公式在新站上的中位误差从 2.31 倍增至 2.45 倍，因此保留原模型。部分特征采集晚于目标月，原样本也参与了方案选择。不能据此保证新网站、国内商业网站或高校官网的精度。

[V26 新站核验](docs/v26.md)补充 15 个主机的 43 个完整站月。[V30 校园与产品网站补证](docs/v30-evidence.md)新增 5 个完整站月，[V33](docs/v33.md#中文说明)又补录 45 个历史站月。**30 个公开计数器站点共 172 个完整站月**。其中 6 个外部验证站点可复用原网址估算，18 个补录月份中有 8 个误差低于 1.8 倍。它们复用了旧站点。校园手册和机器人队分站都不能代表大学官网。相同统计期和主机有公开计数时优先展示实测，实测不算模型命中。[V25 政府网站年报](docs/v25.md)按全年口径另行评估。

[V27 美国联邦网站回测](docs/v27.md)采用滚动 30 天窗口。对全部 181 个域名强制评分，低于 1.8 倍的从 99 站增至 106 站，区间覆盖 164 站。按网页展示规则，返回的区间都太宽，只显示上下界。另 18 个匹配信号较弱的站点仅有 1 站达标。

[逐站误差与反例](docs/v32.md#中文说明) · [中文小站的适用条件](docs/monthly.md) · [全部评测](docs/studies.md)

<details>
<summary>复现实验与离线回放</summary>

只想体验模型回放时，可下载[最新发布版](https://github.com/MounasCat/traffic-watch/releases/latest)中名为 `traffic-watch-v*.zip` 的附件。解压后在项目根目录运行 `python -m traffic_watch serve --port 3001`，用 Python 3.12 标准库即可启动。GitHub 自动生成的 Source code 压缩包不含回放文件。

**V24.1 更新了可选训练依赖。**曾安装年报或精度实验依赖的用户，请按[升级说明](docs/v24.md#可选训练环境升级)新建环境。日常查询和离线实测无需安装这些依赖。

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

</details>

## 项目导航

从 [Worker 路由](live/src/worker.js) 进入 [v1 适配层](live/src/server/api-v1.js)，再按需阅读[数据源编排](live/src/sources.js)、[估算逻辑](live/src/reach.js)和[架构图](docs/architecture.md)。

| 目录 | 内容 |
| --- | --- |
| [live/](live/) | 在线前端、Cloudflare Worker、D1 迁移、数据源与站内时钟 |
| [traffic_watch/](traffic_watch/) | 数据抓取、Spark 聚合、时间序列模型和离线评测 |
| [web/](web/) | 独立的回放看板，使用[回放数据契约](docs/replay-schema.md) |
| [data/china/](data/china/) | 666 个政务网站的 2,136 条年度样本、元数据与实验输出 |
| [tests/](tests/) · [live/test/](live/test/) · [scripts/](scripts/) | Python 与 JavaScript 测试、烟测和发布工具 |

公开站点通过 [GitHub Actions](https://github.com/MounasCat/traffic-watch/actions/workflows/traffic-refresh.yml) 每天刷新到期数据，计划时间为北京时间 10 点，实际执行可能延迟。[更新部署说明](live/README.md#现有-sites-托管)区分站内时钟、定时脚本和 ChatGPT 任务，只需启用一种。可以通过[更新状态](https://traffic-watch.verdantelm2048.chatgpt.site/api/updates/status)核对触发方式和数据日期。新增年报写入线上数据库，固定评测样本保持不变。

## 数据与复现

默认实验由 [config.toml](config.toml) 固定数据日期、NAB 提交、模型和校准分位数。评测数据来自 [Wikimedia Pageviews](https://dumps.wikimedia.org/other/pageviews/readme.html)、[NAB](https://github.com/numenta/NAB/tree/ea702d75cc2258d9d7dd35ca8e5e2539d71f3140)、[美国 DAP](https://analytics.usa.gov/data/) 和[中国政府网站公开年报](data/china/sources.json)。数据使用遵循各来源的许可与要求，仓库保留 [NAB 许可](docs/NAB-LICENSE.txt)。

## 贡献与使用

- [贡献指南](CONTRIBUTING.md)包含开发环境、测试和发布步骤。安全问题请通过[私密渠道](SECURITY.md)报告。
- 原创代码与随附的软件说明采用 [MIT 许可](LICENSE)，使用和分发时请保留许可与版权声明。详见[著作权说明](COPYRIGHT.md)。
- 榜单、年报与第三方数据适用各自的条款。复用前请查阅[数据来源与许可](docs/data-sources.md)，尤其注意涉及非商业用途的限制。
