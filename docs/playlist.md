# Playlist Out · UTC web pageviews

[Playlist Out](https://playlistout.lengxiqwq.com/) is a Chinese-language single-page web application. Its publisher exposes a web pageview counter. The two rows below represent **one site**. Its time zone differs from the Shanghai-time evaluation group. An independent forecast for November was [frozen before evaluation](https://github.com/MounasCat/traffic-watch/commit/4884eb3d6f0bd8eb95fba8199b7e51fcf7cd7e63).

| UTC month | Days | Web PV | Scope |
| --- | ---: | ---: | --- |
| 2026-10 | 31 | 3,019 | Historical check across the publisher’s counter migration |
| 2026-11 | 30 | 5,230 | Separate tool-site evaluation |

The public counter has no hostname filter. The totals describe the application as measured by its publisher. The [production entry point](https://github.com/LengxiQwQ/playlistout/blob/2bda8251d7bb29955caed0dba5f6416af1a800d3/web/src/main.tsx#L10-L25) redirects playlistout.com and www.playlistout.com to the [canonical host](https://github.com/LengxiQwQ/playlistout/blob/2bda8251d7bb29955caed0dba5f6416af1a800d3/web/public/CNAME). The audience’s geographical distribution and exact per-host breakdown are unknown.

## Replay

Use Python 3.11 or newer. The script uses the standard library. It reads only the publisher’s public GitHub archive and writes no third-party data.

```sh
python -m traffic_watch.playlist
python -m traffic_watch.playlist --download
python -m traffic_watch.playlist --raw
```

The first command verifies the bundled summary and month arithmetic offline. The second checks the [pinned archive](https://github.com/LengxiQwQ/playlistout/blob/2ce17c30393aab6261ccc13fc38a61f9b4e040da/insights/traffic.json) and reconstructs all 61 days. The third additionally verifies 63 individual [public snapshots](https://github.com/LengxiQwQ/playlistout/tree/2ce17c30393aab6261ccc13fc38a61f9b4e040da/insights/raw). The --stdin option accepts the exact original archive bytes. To reproduce the JSON checksums, sort object keys recursively, use compact JSON separators and append one LF before computing SHA-256. All included keys and values in the checksummed subsets use ASCII.

## 口径与计数核验

站主 [Web 统计归档脚本](https://github.com/LengxiQwQ/playlistout/blob/2bda8251d7bb29955caed0dba5f6416af1a800d3/scripts/utils/collect.py#L232-L245) 将公共网站计数保存在 website_snapshots，与 GitHub 仓库访问及克隆量分列。只提取采集时刻、全站累计 PV 和 UTC 当日累计 PV。用同一快照的累计量减去当日累计量，可得当日零点以前的累计 PV。相邻零点累计量之差即当天的 PV，下月 1 日与本月 1 日的零点累计量之差即当月 PV。

| UTC 日界 | 零点以前的累计 PV | 当日公开出处 |
| --- | ---: | --- |
| 2026-10-01 | 564 | [站主原件](https://github.com/LengxiQwQ/playlistout/blob/2ce17c30393aab6261ccc13fc38a61f9b4e040da/insights/raw/20261001T085324Z.json) |
| 2026-11-01 | 3,583 | [站主原件](https://github.com/LengxiQwQ/playlistout/blob/2ce17c30393aab6261ccc13fc38a61f9b4e040da/insights/raw/20261101T091300Z.json) |
| 2026-12-01 | 8,813 | [站主原件](https://github.com/LengxiQwQ/playlistout/blob/2ce17c30393aab6261ccc13fc38a61f9b4e040da/insights/raw/20261201T191129Z.json) |

从 2026 年 10 月 1 日到 12 月 1 日，共 63 份站主源快照，与总表逐条相符。站主生成时间与采集标记相差均不到 18 秒，各次采样距离最近 UTC 零点均超过 4.8 小时。10 月 11 日有两份快照，两者给出相同的零点累计量。62 个日界完整，61 个日增量均为正且覆盖各次采样时已发生的当日浏览量。逐日求和与首尾日界相减属于同一组数据的内部一致性核验。

### 并发、重复计数与适用范围

- [服务端统计](https://github.com/LengxiQwQ/playlistout/blob/2bda8251d7bb29955caed0dba5f6416af1a800d3/worker/src/stats/public-v2.ts#L141-L185) 用同一 SQL 查询读取累计量和当日计数，当日并发产生的浏览量同时进入两项，在相减时抵消。写入使用[数据库原子累加](https://github.com/LengxiQwQ/playlistout/blob/2bda8251d7bb29955caed0dba5f6416af1a800d3/worker/src/analytics/v2-recorder.ts#L172-L184)。10 月初的[旧版实现](https://github.com/LengxiQwQ/playlistout/blob/4b0ca682ac48476c498552e143174fb97a91cb8c/worker/src/stats/index.ts#L202-L260)也在一次查询取两项，切换期有[累计量衔接基线](https://github.com/LengxiQwQ/playlistout/blob/2bda8251d7bb29955caed0dba5f6416af1a800d3/docs/ANALYTICS-V2.md#L209-L214)。因此首选整个 11 月的统一口径。
- [网页组件挂载](https://github.com/LengxiQwQ/playlistout/blob/2bda8251d7bb29955caed0dba5f6416af1a800d3/web/src/App.tsx#L78-L86)时发出 visit 事件，[每个接受的事件累加一次 page_view](https://github.com/LengxiQwQ/playlistout/blob/2bda8251d7bb29955caed0dba5f6416af1a800d3/worker/src/analytics/v2-recorder.ts#L328-L329)。[过滤自动化访问并另行记录去重访客](https://github.com/LengxiQwQ/playlistout/blob/2bda8251d7bb29955caed0dba5f6416af1a800d3/worker/src/analytics/v2-recorder.ts#L484-L514)。刷新和并发打开多个页面均可能累加。工具内部交互不一定重新挂载。
- [前端发送](https://github.com/LengxiQwQ/playlistout/blob/2bda8251d7bb29955caed0dba5f6416af1a800d3/web/src/api/telemetry.ts#L212-L249)若遇网络异常，会尝试以 sendBeacon 补发。原请求若已入库但响应丢失，补发可能重计。拦截、断网也可能漏计。该基准反映发布方实际记录的 Web 计数，不能推断绝对人类浏览量。

## Provenance

Website metrics published by [LengxiQwQ / Playlist Out](https://github.com/LengxiQwQ/playlistout). Upstream code © 2026 LengxiQwQ under the [MIT License](https://github.com/LengxiQwQ/playlistout/blob/2ce17c30393aab6261ccc13fc38a61f9b4e040da/LICENSE). No separate statistics redistribution license was identified. This package contains derived aggregates, source links, checksums and an independent verifier. The upstream archive, source code and request records are excluded.
