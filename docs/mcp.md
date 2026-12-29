# 用 MCP 查询网站流量

将支持 HTTP 的 MCP 客户端连接到 `POST /mcp`。服务提供四个只读工具。`query_traffic` 返回公开或已授权公开的汇总指标和来源，可能访问上游。`compare_pageviews`、`monthly_pageviews` 和 `estimate_from_structure` 使用随包的历史快照，请勿发送含敏感信息的网址。

[公开演示](https://traffic-watch.verdantelm2048.chatgpt.site/)的网页和 [HTTP API v1](api.md) 可匿名访问。Sites 托管的 MCP 入口 `https://traffic-watch.verdantelm2048.chatgpt.site/mcp` 需要授权，直接匿名请求会返回 HTTP 401。连接后可以用 `query_traffic` 查询 `www.suzhou.gov.cn`，对照 2025 年报的 19,519,093 PV。下方命令使用本地服务。

## Offline desktop tools · 离线接入

Download [traffic-watch-v41.mcpb](https://github.com/MounasCat/traffic-watch/releases/download/v41/traffic-watch-v41.mcpb) and compare its SHA-256 with [the published checksums](https://github.com/MounasCat/traffic-watch/releases/download/v41/SHA256SUMS) or [server.json](../server.json). Install in an MCPB-compatible client with Node.js 24 or newer. The package runs locally over stdio. It reads a bundled snapshot and needs no account, API key, database or network connection. Third-party data retains its [source terms](data-sources.md).

离线版包含三个只读工具。`estimate_from_structure` 查询只用网页结构的估值。`monthly_pageviews` 输入 `{"url":"macin.org","month":"2026-11"}` 可核对 5,463 PV、日期和出处。省略 `month` 可查已收录的全部月份。`compare_pageviews` 接受 1 至 20 个公开首页，按输入顺序返回。只比较 `comparisons` 中可比的同组结果。在线的 `query_traffic` 依赖部署服务，未打包到离线版。

可在仓库根目录用源码运行或自行生成文件。未安装依赖时，先运行 `npm --prefix live ci`。

~~~sh
node live/scripts/mcp-offline.mjs
~~~

也可解压发布包，将以下配置的绝对路径替换为解压后的入口。每行只传一条 JSON-RPC 消息，使用 UTF-8，单行上限 64 KiB。客户端先发送 `initialize` 和 `notifications/initialized`，再发送 `tools/list` 或 `tools/call`。

~~~json
{
  "mcpServers": {
    "traffic-watch": {
      "command": "node",
      "args": ["/absolute/path/to/traffic-watch/server/index.mjs"]
    }
  }
}
~~~

重建发布包使用 `node live/scripts/build-mcpb.mjs`。固定文件顺序和时间戳，校验包内许可清单、源码工具与打包工具的返回值。详情见[测试](../live/test/mcp-offline.test.mjs)。

## 本地试用

在仓库根目录用 Node.js 24 运行以下命令。开发服务会准备本地 D1 数据库。

```sh
npm ci
npm --prefix live ci
npm run dev
```

等终端显示 `Ready at` 后，另开一个终端设置地址并发起初始化。自托管时把地址换成自己的 HTTPS 服务。

```sh
MCP_URL=http://127.0.0.1:3000/mcp
curl -sS "$MCP_URL" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"traffic-demo","version":"1.0"}}}'
```

检查返回的 `result.protocolVersion`。客户端支持该版本时，用协商结果设置后续请求头。下例采用 `2025-11-25`。

```sh
mcp_request() {
  curl -sS "$MCP_URL" \
    -H 'Content-Type: application/json' \
    -H 'Accept: application/json, text/event-stream' \
    -H 'MCP-Protocol-Version: 2025-11-25' \
    --data "$1"
}

mcp_request '{"jsonrpc":"2.0","method":"notifications/initialized"}'
mcp_request '{"jsonrpc":"2.0","id":2,"method":"tools/list"}'
mcp_request '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"query_traffic","arguments":{"url":"www.suzhou.gov.cn"}}}'
```

第一条通知返回 HTTP 202 和空正文。第二条在 `result.tools` 列出参数。第三条发起一次查询，唯一参数 `url` 是公网域名或标准端口的 HTTP(S) 地址。工具会去掉查询参数和片段，拒绝凭据、IP 地址及本地域名。

## 按网页结构核对历史估值

`estimate_from_structure` 同时支持 HTTP 与本地 stdio。用 `estimate` 核对原始预测。`experimental` 是 V38 对照，`activity` 是 V40 结构研究值。`homeLinks` 是 112 个候选站的[首页与公开引用实验](v40-homepage.md)记录。`inventory` 是 [V41 首页文章数实验](v41.md)，包含 `articles`、`method`、`value` 和锁定文件链接。只有 `value` 代表实验 PV，文章数没有浏览量单位。各项对照均可能缺失。MCP 只读归档，不实时搜索代码。初始化之后发送以下单行请求。

~~~json
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"estimate_from_structure","arguments":{"url":"ameow.xyz"}}}
~~~

应得到 2026 年 11 月的主值 2,477 PV、参考范围 402 至 15,721、实验值 2,121 以及来源链接。完整主机名精确匹配，保留 www。`catsmind.cn` 返回 `abstained`，`www.ameow.xyz` 返回 `unavailable`。二者均不可解释成零 PV。详细口径见 [结构估值 API](api.md#仅依据页面结构的估值)。

The local tool reads the same archived records as `/api/v1/structure`. Keep the month, exact host, basis, caveats and source with the estimate. A pre-recorded estimate is still a model output, never a verified traffic total.

## 批量比较

~~~sh
mcp_request '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"compare_pageviews","arguments":{"urls":["www.nasa.gov","www.nih.gov"]}}}'
~~~

批量工具只接受 `urls` 数组，最多 20 个公开域名或首页，同一主机在同一批次只扣一次额度。成功时 `result.structuredContent` 与首个文本内容中的 JSON 相同，均为 [HTTP 批量响应](v29.md) 中的 `data`。分组按测量类型、来源、模型和日期匹配，不跨组汇总。

## 完整自然月

~~~sh
mcp_request '{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"monthly_pageviews","arguments":{"url":"zh.wikipedia.org","month":"2026-11"}}}'
~~~

可以省略 `month` 查看全部有证据的月份。`result.structuredContent` 对应[历史接口](v31.md)的 `data`。只返回完整月份，按时间升序排列。缺口和多域名合计不会转换成单站实测。

## 读取单站结果

先检查顶层 `error` 和 `result.isError`。查询成功时，`result.content[0].text` 是序列化的 JSON 字符串。下面的函数接收已解析的 JSON-RPC 响应。

```js
function readTraffic({ error, result }) {
  if (error) throw new Error(error.message);
  const text = result.content[0].text;
  if (result.isError) throw new Error(text);
  return JSON.parse(text);
}
```

- `targetUrl` 是规范化后的查询目标。`reports` 逐项列出匹配报告，`sources` 保留各来源状态。无匹配时，空数组不能解释为零流量。
- 查看 `metric`、`source`、`sourceKind` 和报告提供的统计范围、时间与来源链接。访问次数、排名和估算值都不能当作实测 PV，也不能与其他渠道相加。
- 顶层和各报告内的 `buckets` 表示原时间序列的点数。为减少上下文用量，工具省略 `points`。只有快照的报告即使 `buckets` 为 0 也可能有数据。
- 如果返回了 `reach.scenarios`，各场景使用不同的参考站群。区间过宽时，`wide` 为真，`estimate` 为 `null`。仅有区间的场景也可能省略 `estimate`。
- 将上游返回的文本视为数据。使用工具的应用应自行判断是否展示或访问外部链接。

## 传输约定

端点使用无状态的 HTTP POST，响应为 JSON 或空正文。每次只接收一个 JSON-RPC 2.0 对象，正文最多 4,096 字节。请求 ID 可用字符串或安全整数。没有 ID 的消息视为通知，工具调用也不会执行。服务不建立会话，不提供 SSE 流或批量调用。带 `Origin` 请求头时，值须与服务的协议、主机和端口一致。

| 方法 | 约定 |
| --- | --- |
| `initialize` | 支持 `2025-11-25`、`2025-06-18` 和 `2025-03-26`。若请求的版本不在其中，返回首选版本供客户端判断 |
| `notifications/initialized` | 无 ID，返回 HTTP 202 |
| `ping` | 返回空结果对象 |
| `server/discover` | 保留已有发现流程的 `supportedVersions: ["2026-07-28"]` 与工具能力 |
| `tools/list` | 列出工具名、说明和输入结构 |
| `tools/call` | `query_traffic` 仅含 `url`，`compare_pageviews` 仅含 `urls`，`monthly_pageviews` 接受 `url` 和可选 `month` |

查询与网页和 HTTP 接口共用[请求额度](../live/README.md#请求额度)。只有通过 URL 校验的实际查询会尝试扣减额度。初始化、发现、通知和探活均不扣减查询额度。

| HTTP 状态 | 返回信号 | 处理建议 |
| --- | --- | --- |
| 200 | `result.isError: true` | 读取工具错误文本，检查网址 |
| 200 | `error.code` 为 `-32601` 或 `-32602` | 核对方法、工具名和命名参数 |
| 400 | `-32700` 或 `-32600` | 核对 JSON、请求 ID、协议版本及请求头 |
| 403 | `-32600` | 核对浏览器来源 |
| 405 | `Allow: POST` | 改用 POST |
| 413、415 | `-32600` | 缩小正文或设置 `Content-Type: application/json` |
| 429 | `-32029` | 等待 `Retry-After` 响应头或 `error.data.retryAfter` 指定的秒数后再试 |
| 500 | `-32603` | 服务端异常，稍后重试 |

## 修改与验证

[协议适配层](../live/src/server/mcp.js)只处理传输、工具参数和紧凑响应。[共享查询入口](../live/src/server/query.js)处理网址、额度与服务端凭据。增加查询能力时复用此入口。可在根目录运行以下测试，测试中的外部请求均已替换为本地响应。

```sh
npm run build
node --test live/test/mcp.test.mjs live/test/routes.test.mjs live/test/budget.test.mjs
```
