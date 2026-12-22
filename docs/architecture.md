# 架构和数据边界

在线服务与离线实验可以独立运行。两者共享标注过日期的公开数据快照，线上查到的新记录单独保存，以便重复验证同一版模型。

```mermaid
flowchart LR
  Browser[浏览器] --> HTTP[Worker 路由]
  MCP[MCP 客户端] --> HTTP
  HTTP --> SnapshotAPI[只读 PV 快照接口]
  SnapshotAPI --> Budget
  HTTP --> Budget[按操作分组的请求额度]
  Budget --> Query[规范化网址与查询]
  Query --> Providers[公开数据和授权数据]
  Query --> DB[(D1)]
  Query --> Snapshots[固定快照]
  Clock[站内时钟或原生 Cron] --> Jobs[调度和批次处理]
  Cloud[托管云任务] --> Maintenance[HTTP 更新入口]
  Maintenance --> Jobs
  Jobs --> DB
  Dumps[Wikimedia 转储] --> Spark[PySpark]
  Spark --> Parquet[(Parquet)]
  API[小时 API 与 NAB] --> Eval[训练、校准和测试]
  Parquet --> Eval
  Eval --> Manifest[回放清单和序列]
  Manifest --> Replay[离线回放看板]
```

## 从一个网址到一份报告

1. [Worker 入口](../live/src/worker.js) 分发网页、API、计数和旧链接。静态资源通过构建阶段打入 Worker，在运行时不要求文件系统。
2. [HTTP](../live/src/server/http.js) 和 [MCP](../live/src/server/mcp.js) 共用[查询入口](../live/src/server/query.js)，统一清理 URL、处理密钥与调用 [resolveTraffic](../live/src/sources.js)。公开 API 的结果按指标、主机和来源组织。
3. [主查询界面](../live/src/traffic-client.js) 协调请求和报告展示。[对比](../live/src/workspace/compare.js) 与[关注](../live/src/workspace/favorites.js) 各自维护请求代次和界面状态，公用[统计逻辑](../live/src/workspace/metrics.js)。
4. [周期计算](../live/src/periods.js) 保留原始报告区间。任一天缺测时，不补零计算环比。30 天滚动报表以截止日对齐，相互重叠的窗口不能相加。[CSV 导出](../live/src/workspace/export-rows.js) 保留统计对象、起止时间与来源。

[请求额度](../live/src/server/budget.js)只在有效查询进入供应商逻辑前扣减。D1 的单次写语句同时判断客户端与全站计数，任一额度耗尽则两者都不变。刷新和管理使用独立分组，原生时钟不经过 HTTP 额度。详见[额度与重试规则](../live/README.md#请求额度)。

## 开放接口的维护边界

- [v1 适配层](../live/src/server/api-v1.js) 管理 GET 与 POST 参数、CORS、请求 ID 和错误格式。只有这组只读路由允许无凭据跨域访问。旧版 UI 和 MCP 保留各自的协议。
- [实时查询](../live/src/server/query.js) 规范化网址并扣减一次额度，再调度提供方。[响应映射](../live/src/server/reports.js)显式选取公开字段，避免暴露上游错误、内部状态和原始凭据。面板的任意新增字段不会自动进入 v1。
- [固定快照](../live/src/server/estimates.js) 在首页校验和额度检查后运行，读取发布包内的实测数据或域名模型。它只使用 D1 计量请求，查询时不访问第三方网站。
- 接口有变动时，更新 [OpenAPI](../live/src/server/openapi.json)、[接入说明](api.md)与[契约测试](../live/test/api-v1.test.mjs)。测试用打包后的 Worker 处理请求、模拟上游并用规范校验响应。

## 更新和持久化

- 本机 `npm start` 和独立 Workers Cron 均从 [scheduler.js](../live/src/scheduler.js) 进入。先在 D1 原子领取任务，抢占失败时直接返回。站内模式下 HTTP 更新入口返回 403。
- 当前托管实例使用绑定的云任务和[维护接口](../live/src/server/maintenance.js)。更新只处理到期条目，接口不接受指定域名或替换数据。GET 状态查询仅执行读取。
- [数据库迁移](../live/drizzle/) 负责表与索引。已应用的迁移保持不变，结构变化另加编号文件。查询结果和任务记录使用独立字段保存统计日期与检查时间。
- 关注列表、阈值和外观保存在浏览器。到期的排名订阅由服务端清理。采集站点需要验证域名，第三方统计依赖对应来源的覆盖与许可。

## 实验与发布

[数据管道](../traffic_watch/pipeline.py) 聚合 Wikimedia 转储，写入分区 Parquet 和 ETL 收据。[评测程序](../traffic_watch/evaluate.py) 核对收据和配置，再按时间顺序生成拟合、校准与测试结果。各序列写入以内容哈希命名的文件，随后更新清单。

跨域估算还包含两套独立任务。美国 DAP 以根域为组留出，国内年报使用跨站、跨地区和跨年验证。修改估算策略前请核对[实验报告](report.md)和[国内验证说明](china.md)。

[发布脚本](../scripts/package.py) 只收录源码、文档、部署模板、评测数据和当前清单所引用的回放文件。打包前验证每条序列的校验值，验证压缩包完整性后再替换上一版。
