# 流量观察 · 网站流量监控

按网址查询可用数据。查询会保留所有匹配来源，分别呈现浏览量、访问次数、估算、域名排名、平台下载量、项目活跃度与访问体验。

## 公开页面

[中文看板](https://traffic-watch.verdantelm2048.chatgpt.site/?lang=zh)和[英文看板](https://traffic-watch.verdantelm2048.chatgpt.site/en)共用概览、年报、网站对比、关注列表、模型评测、来源目录和指标说明，均可生成带来源和日期的 PNG。`/en/dashboard` 兼容原来的看板链接。固定快照查询位于 `/en/check`，原有的[多站对比和已保存搜索](../docs/v28.md)位于 `/en/compare`。`/challenge` 提供站长实测，`/guide` 提供指标指南，[站长工具](../docs/v30.md)位于 `/lab`。这些工具的英文版使用 `/en` 前缀。私有实测与预测输入仅在本机处理。另有[离线双语查询包](../docs/v24.md)。

首页无参数、无锚点时按本机保存的选择和浏览器语言显示。只带目录标签 `?via=directory` 或 `?ref=realrank.lol` 的根链接沿用这条规则。页首切换语言只保存语言代码。分享报告使用 `/lookup/<host>` 或 `/en/lookup/<host>`，文章和对比条件保存在链接片段中。站点地图只列出固定页面，查询结果不参与索引。

维护看板时只编辑 `src/traffic.html` 和 `src/showcase/` 里的共享组件。`scripts/dashboard-pages.mjs` 在构建时翻译文字和无障碍标签，缺少静态译文会使构建失败。译文位于 `src/locales/`。动态文案使用 `ui()` 或 `ui` 模板字符串，参数依次写作 `{0}`、`{1}`。仅在显示时翻译数据源名称，保留 API 返回值、原始引文、选项值和筛选键。运行 `npm test` 会检查两种语言的控件、图形、交互与回测数字。

[V41 核对页](../docs/v41.md)位于 `/blind` 与 `/en/blind`。它们共用 `src/blind/portable.html` 和结构估值快照，构建脚本将托管页的脚本和样式分开。`/traffic-watch-check-url.html` 返回可单独保存的离线文件。下载版不包含统计脚本。输入域名、实测 PV 和逐日 CSV 的比较都在浏览器内完成。未收录的主机可选择 V40 命令行工具生成的 JSON 仅作自测。存档内的预测或拒估不能被导入文件覆盖。展开 45 站回放后，可按备案标记、实测规模、迁移组和留出方式切换。回放误差门槛只影响图表。核对页的查询不会向 API 发送输入。要在服务端查询同一份结构存档，请用 `GET /api/v1/structure?url=ameow.xyz` 或对应 POST 接口。

[V42 配对回放](../docs/v42.md)只随页面发送匿名分组和误差分档。切换“隐藏目标地图”时，逐站和整来源使用不同的四列。缺失估值保留在分母，操作不检索 GitHub，也不读取站长输入的 PV。

旧地址 `/traffic-watch-check-v40.html` 保留下载兼容。固定版本请使用对应的 GitHub Release。

V40 逐月核对页位于 `/stability` 与 `/en/stability`。用 38 个站的 231 份历史月报比较主估值、实验值和事后最优值。换算按每月天数进行，整数取整时遇到正好一半则取偶数。在仓库根目录运行 `python -m traffic_watch.cold_calendar --web` 可复核并生成 `src/data/cold-calendar.json`。分享图由 `node live/scripts/stability-cover.mjs` 从同一份数据绘制。详见[跨月核对](../docs/v40-validation.md#跨月核对)。

[中英文小站回测](../docs/v36.md#中文说明)分别位于 `/benchmark` 与 `/en/benchmark`，共享同一组公开计数。`?method=latest&limit=15&scope=icp&paired=1` 只看五种方法都有记录、首页带备案号的站点，阈值为 1.5 倍。`limit` 可选 15、18、20、30、50。`method` 可选 `structure`、`revised`、`automatic`、`latest`、`replay`。仅最后一项包含揭晓以后的修复。

### 发布前验收

在 `live/` 目录中使用 Node.js 24.5+。将示例域名替换为待验收站点的 HTTPS 根地址。本地开发可使用 `http://127.0.0.1:3000`。

```sh
node scripts/check-deployment.mjs https://your-domain.example
```

命令核对 OpenAPI 3.1、站点地图、十二个公开页面的语言标记、规范链接、四张分享图及离线核对页，也会检查两份月度记录、单站实测、单站估算、一次网页结构查询和一组批量比较。查询只读快照，共扣七个查询额度，其中批量请求按两个去重主机计算。不访问第三方数据源。检查失败会返回非零退出码。若 OpenAPI 返回 404，先核实目标版本和反向代理路由。示例随快照更新时，请同步核对脚本和[实测说明](../docs/v24.md)。

在 `live/` 执行 `npm run build:check` 可生成六个离线 HTML 文件，检查资源引用、内容安全策略、示例核验与逐日预测。`traffic-watch-check-url.html` 还会检查案例切换、语言切换和整批来源回放。执行 `node scripts/audit-batches.mjs` 可对随包的快照主机离线检查接口结构、比较分组与批量核验界面的一致性。

## 对外接入

- [HTTP API v1](../docs/api.md) 提供五个只读查询路径，`/api/v1/traffic` 按来源返回报告，`/api/v1/estimates` 读取固定快照，`/api/v1/history` 核对月度记录，`/api/v1/structure` 查询网页结构估值，[`POST /api/v1/estimates/batch`](../docs/v29.md) 批量比较最多 20 个主机。可从 `/api/v1/openapi.json` 下载 [OpenAPI 3.1 定义](src/server/openapi.json)。
- [MCP 接入](../docs/mcp.md) 通过 `POST /mcp` 调用 `query_traffic`、`compare_pageviews`、`monthly_pageviews` 或 `estimate_from_structure`。原有网页继续使用 `/api/traffic`。
- 仅开放 v1 的无凭据跨域读取。接入、验证、采集和批量更新沿用各自的访问规则。服务端配置的授权来源须允许对外展示。

## 免费来源与覆盖范围

- **公开网站或内容**：Wikimedia Pageviews（包括其他维基项目）、Simple Analytics 公开统计、Matomo 演示站点、GoatCounter 公开计数、Stack Exchange 问题累计浏览量。
- **公开软件平台**：Gitee、GitHub 公开仓库活跃度，npm 和 PyPI Stats 软件包下载量，Hugging Face 模型分发数据。按输入网址识别相应的资源。
- **站主免费接入**：本项目的 D1 页面计数，以及已获得站主授权的百度统计。百度统计只读取部署者明确配置给访客公开的一个域名。
- **其他公开或免费配额**：Tranco 快照；配置 API 凭据后可同时查询 Cloudflare Radar、Chrome UX Report、PageSpeed Insights。Similarweb 通过其授权 API 显示第三方估算，公开版只链接其站外报告。

每项结果有可点击的数据来源。快照、累计数或不同口径的时间序列各自展示。Matomo 官方演示的站点是 divezone.net，GoatCounter 计数只在站点主动公开后可用。公开接口也受上游限额与覆盖影响。

## 可选部署变量

| 变量 | 用途 |
|---|---|
| `BAIDU_TONGJI_TOKEN`、`BAIDU_PUBLIC_HOST`、`BAIDU_SITE_ID` | 允许公开的百度统计站点授权 |
| `CLOUDFLARE_RADAR_TOKEN` | 具有 Radar 只读权限的 Cloudflare 令牌 |
| `CRUX_API_KEY` | 启用了 Chrome UX Report API 的 Google Cloud 密钥 |
| `PAGESPEED_API_KEY` | 启用了 PageSpeed Insights API 的 Google Cloud 密钥 |
| `GITHUB_PUBLIC_READ_TOKEN` | 可选的 GitHub 公共数据额度 |
| `SIMILARWEB_API_KEY` | 具备报表公开展示授权的 API 密钥 |

凭据使用部署平台的服务端环境变量。访客自己的浏览器不会收到这些凭据。

## 请求额度

D1 在同一条 SQL 语句中检查并扣减客户端和全站额度。每个 UTC 整分钟重置，拒绝的请求不扣减另一方的剩余额度。限额按接口调用次数计算。

| 入口 | 每客户端每分钟 | 全站每分钟 |
| --- | ---: | ---: |
| 网页查询、HTTP API v1 与 MCP 查询工具共享 | 60 | 600 |
| 关注、接入和域名验证共享 | 20 | 120 |
| HTTP 排名与数据刷新共享 | 65 | 120 |

批量查询按去重主机数一次性扣除额度。网页一次完整查询通常并行请求流量与参考数据各一次。MCP 的工具发现、静态文件、页面计数和原生定时事件不占用查询额度。新站接入还受原有的每日限制。超限会返回 HTTP 429 和 `Retry-After` 秒数。MCP 同时返回请求 ID 和重试时间。

客户端键为入口提供的 `CF-Connecting-IP` 与窗口、操作组共同计算的摘要。缺少该头时共享匿名额度。部署时只信任会覆盖该头的入口。每组新窗口的首次成功请求清理过期计数。分钟额度不能替代上游账户的账单限制或边缘层防护。

## 开发与验证

```sh
npm ci
npm test
npm run dev
```

默认端口 3000。`npm run build` 生成 Worker、托管清单和 D1 迁移。在没有本地配置时，构建脚本读取 `.openai/hosting.example.json`。使用 Sites 部署前，将它复制为 `.openai/hosting.json`，再填写自己的项目 ID。Git 与源码包均排除这个本地文件。Tranco 榜单通过 `python3 scripts/update-tranco.py --date YYYY-MM-DD` 更新。

界面提供跟随系统、浅色和深色外观，保存选择并响应系统的减少动态效果设置。趋势图支持指针和键盘定位。样式参考 Apple 的公共设计指南中的易读性、触控目标与动效原则。 [外观模式](https://developer.apple.com/design/human-interface-guidelines/dark-mode) · [动效](https://developer.apple.com/design/human-interface-guidelines/motion) · [无障碍](https://developer.apple.com/design/human-interface-guidelines/accessibility)

## 普通域名的免费参考指标

输入网址后，查询会并行读取下列来源。每份结果带有统计对象和来源地址。任何单个来源超时或缺少记录，其他来源仍可返回。参考指标不会进入 PV 累计或异常检测。

| 来源 | 对象与口径 |
| --- | --- |
| Tranco | 前百万域名的近期逐日排名，最多显示 30 个有记录的日期；在线查询失败时可读取前 10 万名的本地快照。 |
| Majestic Million | 依次匹配完整主机名与可注册域名。前 10 万名快照提供全球排名、同顶级域名排名及引用子网、IP 数。[原始榜单](https://majestic.com/reports/majestic-million) 由 Majestic 按 [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) 发布。本项目抽取部分列并建立查询索引。 |
| CrUX 月度榜单 | 按输入的确切 origin 匹配 Chrome 页面加载排名分组，覆盖前 10 万分组。[月度 CSV 镜像](https://github.com/zakird/crux-top-lists) 来自 [CrUX 开放数据](https://developer.chrome.com/docs/crux/methodology/)。 |
| Internet Archive | 最近与以 1996 年为目标日期的可用网页存档，匹配具体路径。 |
| Wikipedia 外链索引 | 中文与英文各取首批最多 50 条指向该域及其子域的 HTTPS 外链，在每个语言版本内按条目 ID 去重。 |
| 注册局 RDAP | 从 IANA 的引导目录查找相应注册局，只展示其返回的域名事件日期。 |

运行 `python3 scripts/update-reference-lists.py YYYYMM` 以最新 Majestic CSV 和指定月份的 CrUX 数据重建索引。脚本保留来源日期，只在两份数据都处理成功后替换文件。构建无需下载外部数据。服务器按需解压索引块，浏览器不下载榜单。

## 浏览量对比和模型评测

前端同时请求流量与参考信息，先返回的结果可以先查看。POST /api/traffic 支持可选的 scope 字段，traffic 查询流量和平台，references 查询域名参考信息。省略时返回合并报告，GET 及 MCP 也提供完整报告。小时数据对比相邻两个完整的 24 小时，日数据对比两组连续 7 天。缺记录时跳过对比。

Tranco 查询按域名缓存公开排名，D1 迁移见 drizzle/0002_tranco.sql。6 小时内复用，刷新失败后最多使用 7 天内的查询记录，页面注明榜单日期与缓存状态。未获得有效记录时仍可读取内置榜单。缓存只保存上榜域名、时间和名次。

模型评测使用主项目的离线结果。重新评测后，将 data/processed/benchmark.json 复制到 live/src/data/benchmark.json，再运行构建。图表中的 WAPE 用所有选中站点的绝对误差总和除以观测量总和。线上 PV 提示用历史同周期中位数及中位绝对偏差判定。

## 对比、关注与访问次数实验

网站对比支持 2 至 4 个公开网址，排名按 Tranco 日期展示，完整小时汇成 UTC 日，日序列沿用原始日期。下载的 CSV 标明查询网址、实际统计对象、来源、指标和日期。苏大、南大、东南、北大、清华和浙大的备用记录来自 Tranco 公开域名 API，截止 2026-12-11。

关注列表只在当前浏览器保存，最多 12 项。已有历史排名的域名可通过 POST /api/watch 开启 30 天跟踪。D1 保存随机订阅标识的散列、域名和到期时间，取消订阅时提交原标识。每日更新的对象为六个示例域名与有效关注域名。POST /api/ranks/refresh 接收空 JSON 对象，按到期时间每批处理最多十个域名，pending 大于零时可继续处理。该接口仅查询 Tranco，按域名加锁，成功后 20 小时、失败后 1 小时才能重试。用 GET /api/traffic?url=suda.edu.cn 读取榜单日期和历史记录。历史按日期合并，最多保留 90 天。最近 7 天内查询成功的记录可在限流时回退。周报与提醒在关注页打开时计算，浏览量按当前查询可读范围汇总。

美国 DAP 数据使用 analytics.usa.gov 的 top-100000-domains-30-days 报表，按 CISA 联邦域名名单过滤，并按主机原名匹配。快照包含实测访问次数、PV 和部分主机的离线验证结果。更新方式见主项目 docs/report.md。CrUX、Majestic 和 Tranco 均使用各自公开的排名数据。DAP 与离线模型快照独立于每日排名任务。

## 维基项目逐日数据

`src/wiki-month.js` 对精确主机名和首页路径返回独立的 30 天快照与历史回测。Wikimedia 实时结果优先，快照不会覆盖词条或混入实时序列。快照记录的是已结束时段，统计日期与上游更新时间分别标示。模型页支持切换全部测试窗口与未参与训练的语言。

## 浏览量推算

`src/pv-estimate.js` 用固定 Tranco 快照按根域查找模型特征。只在特征齐全且处于训练范围内时生成低置信度的 30 天 PV 估算。缺少特征时，最多列出 25 个相近排名美国联邦网站的实测四分位区间。公开 PV 优先展示。用户在 `src/pv-panel.js` 换算的访问次数和浏览深度仅保留在当前页面。

在完整源码包根目录执行 `python -m traffic_watch.pageviews live/src/data` 可以用随包的域名聚合数据重新训练。更新快照时同时更新 Tranco 榜单、月度 CrUX、Majestic 与 DAP 输入，重建 pv-cohort、pv-model、pv-holdouts 和 pv-signals。单主机深度模型通过 `python -m traffic_watch.host_depth live/src/data` 重建。在线排名只用于排名图，列表 ID 不一致时停用快照估算。样本定义、命令和模型限制见完整包的 docs/report.md。

## 国内政府门户年报

访问 `/#annual` 可按名称、网站标识码、域名和年份筛选年度数据，`/api/annual` 提供公开记录。访问 `/lookup/www.suzhou.gov.cn` 查看门户年报与历年来源。仅匹配年报列明的门户主机和去掉 www 的同名主机。不会将政府年报分配至其他子站、学校或滚动 30 天图表。

完整源码包中的 `traffic_watch.cn_reports` 解析 HTML 和文字型 PDF。`traffic_watch.cn_benchmark` 生成 cn-portals、cn-check、cn-metrics 三个文件，发布前需要一起重建和测试。`/#models` 的年度实验单独列出多源与排名基线、留出结果以及跨年预测。复现见完整包 docs/china.md。

## 无人值守更新

每天的检查时间为北京时间 10:00。定时范围是六个示例域名与有效订阅的 Tranco 排名、美国 DAP 报表和国内门户年报。任意网址的第三方查询仍按需执行。站长接入的 PV 依赖真实浏览事件。离线模型和评测快照保留原日期。

### 从 Miniflare 4 升级

Miniflare 5 将本地常驻模式的 D1 文件放在 `.local/clock/d1/`。如果旧版本在 `.local/clock/miniflare-D1DatabaseObject/` 留有需要保留的本地数据，先停服并备份，在首次启动新版前将该目录复制到 `.local/clock/d1/miniflare-D1DatabaseObject/`。不要覆盖已存在的新版数据库。开发模式仍使用 `.local/d1/`，线上数据库不受影响。

### 站内时钟

在本目录使用 Node.js 24.5+ 和 `npm ci` 安装依赖后，执行 `npm start`。站点进程启动时检查是否错过任务，之后每逢整十分钟检查一次数据库里的截止时间。它在进程内调用 `scheduled`，无需浏览器、定时 HTTP 请求或单独的脚本。使用持久目录 `.local/clock`，与纯开发命令 `npm run dev` 和线上数据库隔离。常驻模式使用 Miniflare 在本机运行，默认只监听回环地址，进程停止期间不会执行。需要长期对外提供服务时，使用下述原生托管方式。

独立部署到有管理权限的 Cloudflare Workers 时，复制 `wrangler.example.toml` 为 `wrangler.toml`，填入自己的 D1 库 ID 和对应库名，先运行 `npx wrangler d1 migrations apply DB --remote`，再执行 `npx wrangler deploy`。V24.1 的 Wrangler 预检显示 Worker 经 gzip 压缩约为 7.18 MiB。可先用 `npx wrangler deploy --dry-run` 核对当前构建体积。使用能容纳当前 Worker 大小和 D1 查询量的配额。定时事件由 `[triggers]` 绑定，`UPDATE_MODE=native` 禁用两个 HTTP 刷新入口。只有变量没有定时器时不会执行任务。独立数据库不会自动继承 Sites 上的记录。

`src/scheduler.js` 通过原子领取和十分钟租约防止并发重复。每轮最多处理四批年报或 DAP、两批排名，剩余任务在后续时钟事件继续。单个来源失败保留已有值，按来源期限重试。排名未刷新或任务组异常时最多追加两轮间隔一小时的检查。任务组互不阻塞。关停后重启会补查已到期的数据，不生成离线期间的虚假记录。

### 核实触发方式

读取 `GET /api/updates/status`。其中 `scheduler.mode` 表示当前配置，`lastNative` 记录最近一次真正领取任务的站内时钟事件，`lastHttp` 按组记录最近处理了到期项目的 HTTP 批次。空值表示启用记录后尚未观测到该方式。开始时间 `started`、完成时间 `finished` 和下次可领取时间 `runAfter` 为 Unix 毫秒。执行未完成时 `finished` 为空，`runAfter` 此时为租约到期时间。查看状态不会触发更新。验证独立时钟可运行 `npm test`，其中 test/scheduler.test.mjs 在发出第一次入站请求之前直接检查 D1 的写入结果。

### 现有 Sites 托管

[公开演示](https://traffic-watch.verdantelm2048.chatgpt.site/)使用 `http` 模式。网站负责挑选目标、请求数据、核实来源、写库和控制重试。触发它的可以是普通定时程序，也可以是 ChatGPT 任务。两者都无需访客打开网页，只有后者会唤起 AI。`lastHttp` 只记录有效写入，无法从它判断是谁触发。

#### 使用普通程序定时触发

仓库根目录的 `scripts/refresh-traffic.mjs` 只用 Node.js 22+ 内置模块。使用站点自己的 HTTPS 根地址即可，不需要模型、第三方包、GitHub 写入权限或站长令牌。执行一次会实际更新到期项目。

```sh
TRAFFIC_WATCH_URL=https://your-site.example node scripts/refresh-traffic.mjs
```

- GitHub Actions 方式使用 `.github/workflows/traffic-refresh.yml`。文件须在默认分支并允许 Actions 运行。原仓库使用工作流中指定的公开演示地址。其他仓库默认跳过，需将仓库 Actions 变量 `TRAFFIC_WATCH_URL` 设为自己的公开 HTTPS 根地址。计划时间为北京时间每天 10 点，实际运行可能推迟。公开仓库连续 60 天没有活动时 GitHub 可能停用计划任务，详见[官方说明](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-workflow-runs/disabling-and-enabling-a-workflow)。
- 也可用常开服务器的系统定时器每天执行同一命令。没有持续运行保证的开发会话不适合作为定时服务器。若具备原生 Cron 权限，优先使用上一节的站内时钟，它完全不需要外部请求。
- 切换时先在 Actions 中运行一次，核对运行摘要与站点状态。遇到 `not-due` 表示没有到期项目，不能证明实际写入。观察一次有工作量的定时运行和 `lastHttp` 变化后，再暂停旧 ChatGPT 任务。未完成验证时保留原调度，避免中断。不要同时长期启用两套调度。回退时停用工作流并恢复原任务，无须迁移数据库。独立部署的原生时钟使用不同数据库。
- 摘要中 `native` 表示已跳过启用内部时钟的站点，`busy` 表示另有任务在执行，`partial` 表示部分上游失败或有资料需要核实，`incomplete` 表示队列异常、写入未确认或 DAP 失败并返回非零退出码。请检查运行日志中的阶段和站点状态，避免连续强行重试。

#### 接口与回读

1. 通过站点的公开 HTTPS 接口分别 POST `/api/ranks/refresh` 和 `/api/updates/refresh`。请求头为 `Content-Type: application/json`，正文为 `{}`。这两组操作独立运行，无需用户登录、站长令牌或本地文件。接口只允许触发已到期的公开数据拉取，不接受导入记录或指定网址。
2. 分别按响应的 pending 继续，降到零或单次任务达到上限即停止。排名最多 20 批，其他源最多 40 批，每批后者最多 6 项、2 份 PDF。发生限流、超时或服务端错误时停止该组，保留历史，下次任务继续。重复调度靠数据库原子领取去重，中断的年报和 DAP 任务 2 分钟后释放。中断的详情页会延后到下一日重试，再次中断则转为待核实。inFlight 大于零表示另一个调用仍持有任务，避免并发重复触发。
3. 通过 GET `/api/updates/status` 核对最近尝试时间 checked、最近成功时间 succeeded（Unix 毫秒）、年报累计新增 added、待重试链接 failed、待核实 review 与 DAP 数据截止日 period。pending 只计已经到期且未领取的任务。新版 `annual.jobs` 与兼容字段 `annual.total` 代表来源任务数，`annual.records` 为网站年报库记录数。旧部署没有该字段时不猜测记录数。脚本只读取前后两次状态，确认处理过的批次确实推进了完成时间，避免每天下载完整年报库和重复查询单站。

年报目录见 `src/data/cn-indexes.json` 与 `src/cn-ingest.js`。按北京时间切换上一完整年度，1–2 月每日检查，其他月份每周检查。自动发现仅跟随受信任政府主机的 HTTPS 静态链接，识别网页和文字型 PDF 首页。扫描件、冲突和身份不明的记录不覆盖原值。连续失败 3 次后改为每周重试。新增数据按网站标识码和年度去重，单独保存在 cn_extra。新目录和版式变化仍可能需要维护。

美国 DAP 每日读取 analytics.usa.gov 的 30 天报表，仅更新随包已验证的主机。报表时间倒退、日期窗口不符或匹配率低于 70% 时拒绝替换。每个主机保留自己的统计日期。评测样本、离线榜单与模型不由调度任务改写。

## 流量变化、提醒与导出

- 网站对比支持 2–4 个公开网址。优先选择能在同一天或同一年比较的实测流量，按日期滑动查看精确值。缺失日期保留空白，不插值。复制对比链接会保留网址路径、指标和所选日期，去掉查询参数和原始片段。收件人重新查询可用数据，链接不冻结历史。
- DAP 的一条记录覆盖截止日及之前 29 天。迁移 0007 新增 dap_history。每天成功切换报表时，在同一事务内保存上一期分片，仅保留最近 90 个自然日的历史。按主机和实际截止日去重，缺报时沿用带原日期的最后一次实测。初始快照只在时间范围内或无更新时显示。相邻报表不可相加，计算环比必须取得截止日恰好相隔 30 天的两个窗口。
- 政务年报以网站标识码和相邻自然年计算同比。下载筛选结果包含全部匹配页、上年 PV 和原始年报链接。统计范围可能随年份调整。
- 关注页默认在浏览量下降至少 20% 或排名比 7 天前下降至少 500 名时标记。按日统计须有两个连续、完整的 7 天，年度统计须有上年和前年的数据。日数据、滚动窗口及排名距今超过 3 个 UTC 自然日，或 DAP 主机缺席最新报表时不触发。阈值、关注列表仅保存在当前浏览器。提醒在打开或刷新页面时计算，不发送外部通知。
- 发布前运行 `npm test` 和 `npm run build`。日期对齐、过期、缺测、零基数、滚动窗口和链接校验见 test/periods.test.mjs。分片保留及事务写入见 test/updates.test.mjs。

## 首页与响应式界面

首页以公开网站快捷入口和网址查询为主。提交查询后切换到紧凑查询栏。直接访问 `/lookup/<域名>`、`/#site=…` 或其他页面链接，会打开相应报告或工具。点击品牌回到首页。从其他工具切回概览会恢复本次已打开的报告。工具卡直接展示统计内容、时间范围和来源。

布局、交互和 SVG 模型位于 `src/showcase/`。设计变量见 `src/style.css`。桌面从 1068px 开始，平板为 735–1067px，手机为 734px 及以下。菜单、图库、折叠目录和系统外观支持键盘，动效遵循减少动态效果设置。

外观初始化由阻塞首屏的 `src/theme-init.js.txt` 完成。`src/theme.js` 分开保存用户选择和实际配色，只有配色改变时才触发 View Transitions。系统减少动态效果时直接应用。不支持该 API 的浏览器使用 CSS 颜色过渡。手机菜单关闭后不参与键盘导航，横向画廊支持触控板横滑、Shift 加滚轮、拖动和方向键。

设备示例独立于查询和模型。sample.json 包含 2026 年 12 月 8–11 日中文维基百科的 96 个 UTC 小时 PV、截至 12 月 11 日的苏州大学 Tranco 榜单记录，以及公开门户年报。cities 按苏州、西安、海口排列，覆盖 2021–2025 年。图中展示历史样本，实时查询和定时任务不依赖这些文件。替换样本时应同时核对统计时间、来源与辅助说明。

### 动效与读数

- `src/showcase/digits.js` 按数位匹配前后读数，只为有变化的数字创建过渡。上一帧的字形通过对辅助技术隐藏的伪元素绘制，复制、朗读和导出使用当前真实值。快速拖动时直接呈现最新样本。
- `src/showcase/feedback.js` 配合 `feedback.css` 管理选中框、时间滑块和展开动画。选中框基于控件位置和实际尺寸移动，适应卡片换行。导航、外观切换、工具筛选、对比示例和来源卡片各自用 `--choice-radius` 同步按钮与选中框，外轨圆角另加内边距。浏览器支持原生展开内容过渡时使用 CSS，其他支持 Web Animations 的浏览器按内容高度处理。保留键盘操作和减少动态效果设置。

- `src/view-router.js` 接管站内工具页、分享链接和报告路径，统一处理前进、后退和滚动恢复。保留下载、外链、修饰键和新窗口行为。过渡仅覆盖页面交接，网络请求异步进行。

- `src/showcase/motion.js` 统一管理可中断动画。查询栏在布局变化前后测量实际位置，分享链接直接打开结果。页面隐藏或用户开启减少动态效果时停止未完成的动画。请求不等待动画结束。
- `src/showcase/preview.js` 使用与首页 SVG 相同的 96 条 UTC 小时数据。拖动、悬停或使用方向键可以查阅样本。示例数据独立于查询结果。
- 导航的模糊底层和反光边缘由 `src/showcase/experience.css` 分开绘制。指针只改变边缘光源位置，单帧合并事件。减少动态效果时禁用跟随，减少透明度、高对比度和强制配色时改用实色。
- `src/chart-probe.js` 保留画布上的标记点和竖线。时间范围和当前读数共用图上方的一行，读数只接收横坐标，随容器宽度调整位置和行数。指针事件每帧合并，按有序时间戳二分查找最近的观测值。缺测时不会插值，名次轴和浏览量轴使用绘图函数返回的同一套坐标。
- 修改后可用 `node --test test/feedback.test.mjs test/motion.test.mjs test/theme-motion.test.mjs test/showcase.test.mjs` 针对交互进行回归测试。

`npm test` 包含 DOM 交互测试。发布前还应在可用的浏览器中检查首页、分享链接、触屏滚动、颜色对比和渐显效果。


### 国内政务与高校年报

在 `/#annual` 切换来源，按类别、学校和年份筛选。新增部门只接受经审核的来源主机与站点身份组合，首次收录须重建快照，运行期增量不参与固定评测。高校清单位于 `src/data/cn-campus.json`，保留来源原文、单位和 PDF 页码，按精确主机匹配首页。高校披露为人工复核的静态资料，不参与自然年 PV、滚动流量换算和告警。详见[实验说明](../docs/china.md)。

## 历史来源与缺失数据

在查询页打开 `/lookup/www.suda.edu.cn` 可核对最近一次上榜的具体主机。该结果来自 2026 年 6 至 11 月的固定快照。只在此前上榜而 11 月缺失的域名，共 2,175 个。历史主机不能代替主站流量。模型评测页将历史缺失、连续缺失和国内年度数据分开列出。

`src/data/cn-verification.json` 保存第二批新增的 9 份政府门户年报。查询时优先显示报告，并排除该年已验证的估算。核对旧结果可到模型评测中的年报下拉列表。两批年报分别计算统计量。定时采集不重写验证数据。Worker 的测试样例可在独立检出后使用，完整研究数据由主项目在回归测试中核对。

## 国内网站公开披露

`/lookup/zsb.jmu.edu.cn` 展示招生分站的日均和单日记录。`/lookup/www.chinanews.com.cn` 并列显示两份未标注统计期的材料。国内年报页提供新的披露目录，模型评测页可核对两站五组日均 UV 与日均 PV 的换算。数据为人工核对的历史快照，不参与当前流量告警和排行训练。完整清单为 `src/data/disclosures.json`，逐期结果由主项目中的 `python -m traffic_watch.disclosures` 生成。

### 互动页与隐私

带推广来源标记的核对页会汇总主动查询、点击案例或进入 GitHub 的次数。每个动作每个文档至多记录一次，默认展示不计，忽略开启 GPC 或 DNT 的访问。此类交互不能直接换算为人数。详见[渠道计数口径](../docs/quiz.md)。

`/quiz` 和 `/en/quiz` 共用三组历史公开计数，交互和评分在浏览器内完成。新部署需同时应用 `drizzle/0010_quiz_daily.sql`。`POST /events/quiz` 只接受同源请求和固定的语言、渠道、动作枚举，独立额度为每客户端每分钟 20 次、全站每分钟 300 次。浏览器发送 GPC 或 DNT 时跳过计数。`quiz_daily` 只保存 UTC 日期和分组计数，不存网址、原始来源页、分数、答题选项或用户标识。该表仅供部署方查看。短期限流表沿用其他接口的处理方式。详见[统计口径](../docs/v34.md)。

带固定 `via` 渠道的中英文看板与小测入口另计 `arrival` 和 `lookup`。前者要求跨站文档导航且浏览器标记用户主动操作，排除预取、同站、未知来源和重复标签。后者仅在看板接受当前页第一次由用户提交的查询时发送。两项都尊重 GPC 和 DNT。只有服务器能记 `arrival`，事件接口不接受客户端上报访问。缺少导航头、网络拦截和隐私设置会漏计，请求头也可能被伪造。各项按 UTC 日期、固定渠道和语言相加，不能用作独立人数或精确转化率。请勿通过自点、脚本或重放增加展示数字。公开接口说明可从 `/llms.txt` 找到。

带已知推广标签的跨站导航可写入 `arrival`。需浏览器报告用户主动打开文档，预加载、接口调用和同站跳转均跳过。看板主动查询记为 `lookup`，回测页切换条件和查看记录分别记为 `compare`、`evidence`。三类交互每页各计一次，无渠道不发送。仅保留固定渠道分类，白名单之外的值不会作为标识保存。遵守 GPC 和 DNT。这里统计的是动作次数，不能据此推断独立用户、真实身份或投放收益。
