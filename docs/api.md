# Traffic Watch HTTP API v1

从公网网址查询可追溯的指标。查询均为只读。单站接受 GET 查询参数或 POST JSON，批量查询只接受 POST JSON，不需要在客户端保存上游凭据。

[OpenAPI 3.1 文件](../live/src/server/openapi.json) · [MCP 工具](mcp.md) · [服务部署](../live/README.md) · [中文小站回测](v36.md#中文说明) · [出版站模型](v32.md#中文说明)

| 方法与路径 | 适用场景 | 数据来源 |
| --- | --- | --- |
| `GET /api/v1/openapi.json` | 导入 API 客户端或生成类型 | 当前服务实际打包的规范 |
| `GET` 或 `POST /api/v1/estimates` | 只知道网站域名，想查一个有明确起止日期的 PV 数字或区间 | 随服务发布的固定快照，查询不访问第三方 |
| `GET` 或 `POST /api/v1/structure` | 核对单个主机按网页结构得出的历史月 PV 估值 | 预先记录与历史复算分列，不向目标站或统计服务发请求 |
| `POST /api/v1/estimates/batch` | [批量查询和同口径对比](v29.md)，一次 1 至 20 个网站首页 | 固定快照，按唯一主机扣费 |
| `GET` 或 `POST /api/v1/history` | [完整自然月 PV](v31.md#中文说明)，传入 `url` 和可选 `month`，例如 `2026-11` | 固定公开档案，不补齐缺月，每次一个额度 |
| `GET` 或 `POST /api/v1/traffic` | 需要各来源的时间序列、异常、年报、排名或来源状态 | 公共接口、站主授权公开的汇总、缓存和固定快照 |

[V36 月度看板](v36.md#中文说明)与 `/api/v1/history` 使用同一份档案。查询完整网址时只统计首页所属的已核对范围。两家政府门户使用 `scope=government-portal`，保留 `attribution` 和 `termsUrl`。未知时区返回 `null`。CSV 对有署名要求的记录追加 `attribution` 和 `terms_url`。V36 中 PGSTY 的 GA4 数据也保留署名与许可。

| `scope` | 示例 | 怎样解释月份 |
| --- | --- | --- |
| `host` 或 `host-set` | [macin.org](https://traffic-watch.verdantelm2048.chatgpt.site/api/v1/history?url=macin.org&month=2026-11) | 对照 `hosts`。主机组合只能引用整体月份。 |
| `publisher-host` | [PGSTY](pgsty-months.md) | 站主按主机汇总 GA4 浏览量，时区未知。 |
| `publisher-property` | [方拓](https://traffic-watch.verdantelm2048.chatgpt.site/api/v1/history?url=fangtuo.top&month=2026-11) | 百度统计、Plausible 或站主计数器的统计范围，不保证按主机筛选。 |
| `counter-project` | [devexp.cn](https://traffic-watch.verdantelm2048.chatgpt.site/api/v1/history?url=devexp.cn&month=2026-11) | Statcounter 项目，可能跨域。`months[].positiveDays` 为有正数的日期数，CSV 列名 `positive_days`。全零月不发布。 |
| `web-application` 或 `publisher-site` | [Playlist Out](playlist.md)、[张洪Heo](owner-charts.md) | 站主定义的应用或站点。 |
| `cloudflare-rum-site` | [研究人员个人站](https://traffic-watch.verdantelm2048.chatgpt.site/api/v1/history?url=fengyifan.site) | 受埋点覆盖、抽样和地区过滤影响的 UTC 浏览器载入数，`approximate=true`。 |
| `edge-zone` | [Nextfield](https://traffic-watch.verdantelm2048.chatgpt.site/api/v1/history?url=nextfield.top) | Cloudflare 区域按 UTC 月份统计，可能包括其他主机和自动化访问。 |

历史表收录的项目级数据不能直接当作单域名估算的真值。`/api/v1/history` 能返回项目实测时，`/api/v1/estimates` 仍可能缺少合格的同范围记录。

`/api/v1/estimates` 在目标月缺测且有完整同主机上月计数时，可返回 `basis=prior-month`、`model=prior-weekday` 及来源链接。例子见 [blog.fqzlr.top](https://traffic-watch.verdantelm2048.chatgpt.site/api/v1/estimates?url=blog.fqzlr.top)。历史查询对该站的 11 月仍返回 `month-missing`。`fr-publishers` 中的 `compact` 使用 [V32 市场分布模型](v32.md#中文说明)。比较历史版本时请同时记录代码版本、统计周期和场景。相同域名在不同版本下可能得到不同估值。

## 在线试用

用浏览器打开[在线规范](https://traffic-watch.verdantelm2048.chatgpt.site/api/v1/openapi.json)、[实测示例](https://traffic-watch.verdantelm2048.chatgpt.site/api/v1/estimates?url=pengs.top)或[估算示例](https://traffic-watch.verdantelm2048.chatgpt.site/api/v1/estimates?url=blog.diqigan.cn)即可查看原始 JSON。在线请求只使用可公开的域名，服务会按客户端和全站共享额度限流。

## 运行第一个请求

使用 Node.js 24.5 或更新的 24.x 版本，在仓库根目录运行 `npm --prefix live ci` 和 `npm run dev`。等终端显示 `Ready at` 后，另开终端执行以下命令。部署后将 BASE 改为自己的 HTTPS 服务地址，先确认其提供 v1 规范。

~~~sh
BASE=http://127.0.0.1:3000
curl -fsS "$BASE/api/v1/openapi.json" -o openapi.json
curl -fsS --get "$BASE/api/v1/estimates" --data-urlencode 'url=blog.diqigan.cn'
~~~

当前快照的完整响应如下。网站地图提供结构特征，实际访问可能超出参考范围。

~~~json
{
  "apiVersion": "v1",
  "data": {
    "url": "https://blog.diqigan.cn/",
    "domain": "blog.diqigan.cn",
    "metric": "pageviews",
    "status": "estimated",
    "observation": null,
    "estimates": [
      {
        "basis": "small-sites",
        "model": "sitemap",
        "period": { "kind": "calendar-month", "start": "2026-11-01", "end": "2026-11-30" },
        "value": 3269,
        "low": 524,
        "high": 11862,
        "flags": [],
        "sourceUrl": "https://blog.diqigan.cn/sitemap.xml",
        "peers": []
      }
    ],
    "reason": null
  }
}
~~~

### 输入约定

- 单站查询的 `url` 必填，最长 512 个字符。可传域名或使用标准端口的 HTTP(S) 网址。省略协议默认 HTTPS。拒绝 IP、本地域名、用户凭据和非标准端口。服务会去除查询串和片段。
- GET 将参数分别进行 URL 编码。POST 使用 `Content-Type: application/json`，正文是一个 UTF-8 对象，最多 4,096 字节。不要同时在 POST 的地址上加查询参数。未知字段、重复的 GET 参数和不支持的 scope 会返回 400。
- 只提交可公开的地址。访问日志可能记录 GET 原始地址。流量查询会将适用的域名或路径发送给对应数据源。请勿附带访问令牌、私有路径或个人信息。

## 仅依据页面结构的估值

从 OpenAPI 文件 `info.version = 1.5.0` 开始提供。路径版本仍为 v1。部署后可以用下方请求查一个存档值。

~~~sh
curl 'http://127.0.0.1:3000/api/v1/structure?url=ameow.xyz'
curl -H 'Content-Type: application/json' -d '{"url":"ameow.xyz"}' \
  http://127.0.0.1:3000/api/v1/structure
~~~

输入只接受 `url`。请使用完整主机名或标准 HTTP(S) 首页，保留 www。拒绝路径、登录信息、查询串、片段和额外参数，包括实测 PV。每次有效查询占用一个共享额度。浏览器核对页可直接在本地比较，使用此接口则会把查询的主机名发给 API。

| data.status | 含义 | 示例 |
| --- | --- | --- |
| `estimated` | 有估值。参考区间和参考站数分别见 `estimate.low`、`high` 和 `peers` | ameow.xyz 的 `estimate.value` 为 2,477 |
| `abstained` | 采集时证据不足，保留原始拒估 | catsmind.cn |
| `unavailable` | 档案中没有这个精确主机，查询到此结束 | www.ameow.xyz |

均返回 HTTP 200。缺失与拒估不带估值字段。月份固定为 2026-11，指标为 pageviews。数据来自项目保存的公开页面结构，不包含目标站后台实测。可用记录的 `provenance` 区分 `locked` 预先记录、`control` 对照和 `replay` 事后复算。对应证据为 `sourceUrl`，采集日或最后一次尝试日见 `capturedDayUTC`。

OpenAPI 1.6.0 增加可选的 `data.inventory` 字段。`articles` 是首页标注的文章总数（`archive`）或按末页估出的文章数（`pagination`）。`value` 是实验月 PV，`sourceUrl` 指向结果锁定文件。该字段缺失表示没有可用对照，不能补零。可用 `blog.aiheadn.cn` 检查这条返回路径。详见 [V41 回测](v41.md)。

`basis` 为 `homepage` 时只使用首页，为 `home-and-map` 时另有同站地图，为 `peer-center` 时只有相近类别的小样本稳健中心。`caution=limited-navigation` 提示脚本型或下载站可能严重低估。`experimental` 对应 V38。可选的 `activity` 对应 V40 研究值，并单列 `sourceUrl`。只有 177 个候选主机中此前成功估算的 169 个有此字段。对另行锁定的 112 个仅用首页估算的主机，可选字段 `homeLinks` 返回[首页加公开代码引用的实验值](v40-homepage.md)及独立来源。查询时不会向 GitHub 发送域名。以上实验均不参与主估值评分。可对新站运行 [Python 工具](v40.md)。

## 批量查询

~~~sh
curl -fsS "$BASE/api/v1/estimates/batch" \
  -H 'Content-Type: application/json' \
  --data '{"urls":["www.nasa.gov","www.nih.gov","blog.diqigan.cn"]}'
~~~

`data.items` 对应输入顺序。只比较同一个 `data.comparisons` 组内的数据。重复输入保留原位。格式错误会拒绝整批，缺少证据的主机返回 `unavailable`。详见[批量契约与离线 CSV](v29.md)。

## 如何读取估算

`/api/v1/estimates` 只接收首页。文章路径会返回 400。它查找固定报告期内的公开记录，优先返回同一统计范围的观测值。这里的日期由快照决定，不能据此推算当前月。

| `data.status` | 要读的字段 | 处理方式 |
| --- | --- | --- |
| `measured` | `observation.value`、`hosts`、`sourceUrl` 和 `period` | 引用数值时保留来源和覆盖的主机。例子是 `pengs.top`，报告包含裸域和 www |
| `estimated` | `estimates[]` 中每项的 `basis`、`model`、`period`、`value`、`low`、`high` | 各项代表独立的参考情景。只在日期与口径匹配时采用，不能相加 |
| `unavailable` | `reason` | `outside-coverage` 未匹配快照，`insufficient-signals` 证据不足，`group-only` 只能查到多域名合计。保留缺失值 |

日期范围含首尾两日。`calendar-month` 为自然月，`rolling-30d` 为连续 30 天。当前法国出版站和小型内容站使用 2026 年 11 月，美国联邦参考组使用 11 月 11 日至 12 月 10 日。DAP 实测仅覆盖参与统计的页面。中文计数器按北京时间统计。跨国家或行业使用时，模型误差可能明显增大。

`interval-only` 或 `wide-interval` 表示只发布参考上下界，`value` 为 null。不要自行取中点。`atypical` 表示输入特征组合少见，`includes-subdomains` 特别提醒高校域名包含子域信号。一般域名的估算也可能包含子域。`peers` 仅用于追溯相近样本。

小型网站快照可返回 `basis=small-sites`、`model=home-structure`。`no-sitemap` 表示未取得合格的同主机地图。显示 `stress` 时，`stress.low` 与 `stress.high` 另列包含极端留出误差的范围。若 `high > 100 × low`，网页与接口仅返回区间。示例见 [102no.com](https://traffic-watch.verdantelm2048.chatgpt.site/api/v1/estimates?url=102no.com)。对快照外的站点，可用[本地 Python 命令](v36.md#中文说明)读取公开首页与合格的历史计数。

下例只读取自然月。浏览器调用时可使用相同的 fetch 逻辑，将地址替换为部署域名。

~~~js
const endpoint = new URL("http://127.0.0.1:3000/api/v1/estimates");
endpoint.searchParams.set("url", "v2ex.com");
const response = await fetch(endpoint);
const { data, error } = await response.json();
if (!response.ok) throw new Error(error.code + " / " + error.requestId);

const candidates = data.observation ? [data.observation] : data.estimates;
const month = candidates.find(item => item.period.kind === "calendar-month");
if (month) {
  console.log(month.period, month.value ?? [month.low, month.high]);
} else {
  console.log(data.reason ?? "缺少自然月数据");
}
~~~

## 查询来源和时间序列

~~~sh
curl -fsS "$BASE/api/v1/traffic" \
  -H 'Content-Type: application/json' \
  --data '{"url":"www.suzhou.gov.cn","scope":"traffic"}'
~~~

可选的 `scope` 默认为 `all`。`traffic` 请求流量、披露和平台数据，`references` 只取域名参考信息。返回的 `data.url` 是规范化后的请求地址。报告的 `url` 和 `measuredHost` 指明实际对象，可能与输入不同。网页路径只有在数据源支持时才会返回页面级统计。

**先看可用性。** HTTP 200 表示查询已执行。`data.status` 为 `ready` 时有报告，`partial` 时有报告但部分来源出错，`empty` 时查不到记录，`unavailable` 时没有报告且有来源暂不可用。用 `sources[]` 的 `source` 和 `status` 区分未启用、未覆盖和上游失败。上游未配置或没有数据的情况通常无需重试。

**再选择指标。** 通过 `reports[]` 的 `metric` 和 `sourceKind` 选择报告。允许新增来源和指标，客户端不要依赖数组顺序。每个报告都有来源名称，若有可公开引用的地址则提供 `sourceUrl`。

| 字段 | 语义 |
| --- | --- |
| `points[].time`、`points[].value` | 毫秒时间戳和对应指标数值。日、月以 UTC 零点编码日期，实际统计时区看 `timezone` 和 `note`。访问次数、下载量、排名不得计入 PV |
| `anomaly` | 对有足够历史数据的 PV 序列，返回最近一个完整统计桶的时刻、方向、历史中位数和正常范围。null 表示没有判断 |
| `years[]` | 政务网站年报，包括年度、网站标识码、浏览量、访客、发文量和来源。核对同一标识后再做跨年比较 |
| `windows[]` | 含起止日的 30 天滚动访问次数与 PV。相邻窗口可能重叠 |
| `ranking` | 域名排名、榜单日期、覆盖范围和可用历史。未上榜不代表零访问 |
| `facts[]`、`note` | 来源特有的标签、值、单位以及口径说明，适合展示。自动处理请优先使用结构化字段 |

## 错误、跨域调用与兼容性

出错时检查 HTTP 状态和 `error.code`，无需解析中文提示。错误响应中的 `error.requestId` 与 `X-Request-Id` 相同。排查时只分享请求 ID、时间和脱敏后的参数。

| HTTP | `error.code` | 处理方式 |
| --- | --- | --- |
| 400 | `invalid_request` | 检查 URL、字段、JSON 与路径范围 |
| 404 / 405 | `not_found` / `method_not_allowed` | 核对路径，405 另返回 Allow |
| 413 / 415 | `payload_too_large` / `unsupported_media_type` | 缩短正文或改用 application/json |
| 429 | `rate_limited` | 等待 Retry-After 指定的秒数再试，限制重试次数 |
| 500 | `internal_error` | 记录请求 ID，稍后有限重试 |

v1、旧版网页查询和 MCP 工具共用每客户端每分钟 60 次、每部署每分钟 600 次的额度，按 UTC 整分钟重置。单站查询扣 1 个单位。批量按去重后的主机名数一次性扣除，未通过校验或额度不足时不扣费。预检与规范下载不计入。部署者需确保入口覆盖 `CF-Connecting-IP` 并管理上游费用，详见[安全说明](../SECURITY.md)。

v1 允许跨域无凭据读取，支持 OPTIONS 预检，不接受跨域凭据。旧版 `/api/traffic` 继续服务原有客户端。站点接入、采集、订阅、刷新和管理入口不属于本版本契约。新增可选字段、来源和指标可能随版本更新，破坏性变更将使用新主版本路径。接口数据的使用需遵守[各来源条款](data-sources.md)。
