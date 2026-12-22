# 贡献指南

## 环境和检查

开发环境使用 Python 3.12、Java 21 和 Node.js 24。日常改动先跑本地检查，再按需更新真实数据。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
npm ci
npm --prefix live ci
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/python -m unittest discover -s tests -v
npm run verify
```

`npm run verify` 依次执行格式检查、回放契约测试、在线版构建和 Worker 测试。只修改在线版时，可从根目录执行 `npm run test:live`。开发服务使用 `npm run dev`。从干净的仓库克隆启动开发服务无需创建部署清单，构建脚本会读取样例。

Python 测试包括无需联网的 Spark 小样本，覆盖自定义数据窗口、模型列表、阈值、产物和失败后旧清单的保留。格式化命令是 `.venv/bin/ruff format .` 和 `npm run format`。[CI 工作流](.github/workflows/ci.yml)运行同一组检查。

使用 `python -m traffic_watch serve` 在 3000 端口启动有数据的离线回放看板后，可运行浏览器烟测。Playwright 默认使用由它安装的 Chromium，也可通过 `CHROMIUM_PATH` 指定已有的可执行文件。

```bash
npx playwright install chromium
npm run smoke
```

`TRAFFIC_WATCH_URL` 可覆盖默认的 `http://127.0.0.1:3000/`。烟测覆盖桌面和移动布局、模型和阈值切换、数据源切换、悬浮提示、回放与暂停。在图表内有告警时也会测试告警跳转。

## 扩展评测与界面验证

按照[模型复现说明](docs/traffic-models.md)验证随包的逐日面板、跨站估算和单主机换算。先运行 `npm run build`，再执行 `node scripts/smoke-panel.mjs`。它启动临时 Worker，模拟上游不可用，在 390、820 和 1366 像素宽度下验证评测切换、实测快照和输入换算。设置 `CHROMIUM_PATH` 可使用已安装的 Chromium。

## 代码风格与接口变更

- 遵循 [EditorConfig](.editorconfig)。Python 使用四个空格和 Ruff，JavaScript 使用两个空格和 Prettier。函数名说明动作，字段名标明单位。例如用 `retryAfterSeconds` 表示等待秒数，避免把毫秒传给按秒计时的调用方。
- 将输入校验、数据获取和响应构造分开。对外函数用简短注释说明输入、返回值及可能失败的条件。涉及时间窗口、缺失值处理、并发写入或不同统计口径时，说明选择该规则的原因。避免逐行复述代码。
- 修改公共 API 时同步更新 [OpenAPI 规范](live/src/server/openapi.json)、[HTTP 调用示例](docs/api.md)和[接口测试](live/test/api-v1.test.mjs)。若变更也影响工具调用，请同步更新 [MCP 说明](docs/mcp.md)。检查旧客户端能否继续使用原有的字段、单位和错误码。破坏兼容性的改动应提供新版本和迁移说明。
- 新增查询入口时复用公共 URL 校验和限额逻辑。至少覆盖正常响应、无数据和无效输入。涉及限流或上游服务时，使用可重复的模拟响应检查重试提示和错误处理。测试不要依赖真实密钥。

## 代码和产物

| 位置 | 职责 |
|---|---|
| `live/src/worker.js`、`live/src/server/` | Worker 路由、HTTP、MCP、静态资源和更新接口 |
| `live/src/workspace/` | 对比、关注、分享链接、指标计算与 CSV 行构造 |
| `live/src/scheduler.js`、`live/drizzle/` | 定时任务、执行记录与数据库迁移 |
| `config.toml`、`traffic_watch/config.py` | 默认实验和配置验证 |
| `traffic_watch/sources.py`、`series.py` | 下载、缓存与时间序列规范化 |
| `traffic_watch/pipeline.py` | PySpark 小时聚合和数据完整性检查 |
| `traffic_watch/detector.py`、`metrics.py` | 因果特征、预测、阈值校准与事件计分 |
| `traffic_watch/evaluate.py` | 比较方法、写结果、更新看板清单 |
| `web/app.js`、`chart.js`、`manifest.js` | 看板交互、绘图和数据读取 |

缓存放在 `data/raw/`，按 Wikimedia 日期范围或 NAB 提交归档。每次成功的 ETL 将 CSV 和分区 Parquet 放在 `data/processed/artifacts/<run_id>/`，最后更新 `etl.json`。评测确认 Wikimedia 配置和 ETL 收据一致，再读取 CSV。看板的 JSON 序列按内容寻址，`index.json` 是最后写入的发布清单。发布包只收录当前清单引用的文件。旧实验产物可在没有评测或预览进程使用时从各自目录清理。

## 新数据和新模型

**换一段数据或调整阈值。** 复制 `config.toml` 为 `config.local.toml`，改 Wikimedia 语言和日期、原始文件小时、NAB 类别、Spark 参数或校准分位数。源文件命名不依赖机器特定路径。一次独立运行使用自己的缓存与输出目录。

```bash
.venv/bin/python -m traffic_watch --config config.local.toml \
  --data-dir data/experiment --output-dir data/experiment/replay run
.venv/bin/python -m traffic_watch --output-dir data/experiment/replay serve --port 3001
```

**添加预测方法。** 在 `detector.py` 的 `FORECASTERS` 注册一个键与显示名称，实现 `predict(training_values, features, fit_slice)`。训练目标由拟合段提供，特征必须只用该预测时点之前的观测和已知时钟信息，每行输出一个 `log1p` 尺度预测。把键加到 `evaluation.methods`，添加回归测试后重新跑 `evaluate`。校准、事件计分和看板控件从现有配置自动生成。

**接入另一类时间序列。** 编写一个加载器，生成 `series.Series` 并在 `evaluate.run` 组合加载器时接入。保证序列 ID 唯一，时间戳为严格递增的 UTC 秒，数值有限且非负，且至少有 100 个观测。指定 `benchmark=True` 才纳入基准，同时提供真实标注窗口。新增来源可在 `SOURCE_LABELS` 设置展示名称。变更 JSON 输出时按[回放数据契约](docs/replay-schema.md)维护兼容和验证。

## 提交变更

原创代码采用 [MIT 许可证](LICENSE)。提交前请确认你有权按该许可贡献代码。请通过功能分支提交 PR。不要把密钥、本地部署标识、个人简历或原始访问日志提交到仓库。请先阅读[安全说明](SECURITY.md)和[著作权说明](COPYRIGHT.md)。变更第三方快照时同步更新[来源和许可](docs/data-sources.md)。

在 PR 中说明改动、运行过的检查，以及哪些指标或回放字段受到影响。数据、虚拟环境和生成的看板 JSON 由脚本重建。模型或计分口径变化时，用默认配置重新评测并同步报告。

## 发布

先用默认配置完成真实数据运行，并核对实验报告中的数字，再生成 ZIP。发布命令会验证重放文件校验值和压缩包完整性。

```bash
python scripts/package.py
```

从已提交的干净工作区发布。Git 工作区内，源码文件须同时匹配打包清单并已被 Git 跟踪。解压后的独立工作区依赖显式清单。用 Gitleaks 8.28.0 或更新版本扫描历史和发布包，随后核对附件校验值。若发现告警请先处理再发布。

```bash
gitleaks git . --log-opts=--all --redact
gitleaks dir dist/traffic-watch.zip --max-archive-depth=2 --redact
sha256sum dist/traffic-watch.zip
```

## 跨行业评测

参考 [模型和来源说明](docs/sector-study.md)。在注册新样本前记录指标定义、覆盖域名、观测窗口、取得时间和出处。禁止按模型误差剔除站点。修改提取或训练逻辑时同时验证网页摘要、逐站明细和离线输出。不要把私有分析后台、认证信息或抓取原文写入打包清单。
