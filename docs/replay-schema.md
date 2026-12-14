# 回放数据契约

当前版本为 **2**。评测成功后，`index.json` 是看板唯一的加载入口。看板从清单选择方法和阈值，并按需加载当前序列。改变不兼容的字段时同时调整 `SCHEMA_VERSION`、前端读取器和测试。

| 清单字段 | 含义 |
|---|---|
| `schema_version` | 当前输出版本 |
| `default_series` | 默认序列 ID |
| `sources` | 来源 ID 到显示名称的映射 |
| `series[]` | 序列 ID、显示名、来源、UTC 范围和相对于清单的重放文件路径 |
| `benchmark.methods`、`benchmark.thresholds` | 可选方法与分位数，分位数使用字符串作为 JSON 键 |
| `benchmark.results`、`benchmark.request_series` | 按方法与分位数索引的整体与请求量评测 |
| `etl` | Wikimedia 处理指标与 ETL 收据 |

每个重放文件的 `t` 和 `y` 分别是 UTC ISO 8601 时间戳和观测值。`methods.<id>.expected` 是期望值序列，`bands.<q>.lo` 和 `hi` 是上下界，长度均与 `y` 一致。`alerts` 是触发告警的零起始索引。`windows` 是完整位于测试段的标注窗口。标签用于计分与显示。

单个序列文件名包含内容的 SHA-256 前 16 个十六进制字符。发布先写完内容文件，再原子替换清单，避免看板读到混合版本。发布脚本验证清单里的文件哈希。不支持相应版本的看板会显示可读错误。
