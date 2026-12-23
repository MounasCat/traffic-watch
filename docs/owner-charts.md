# Owner-published monthly charts · 站主公开的自然月图表

These three observations preserve the original [forecast for the two blogs](https://github.com/MounasCat/traffic-watch/commit/c1d1a36e75e97ea37f69872075d52b34bd3e5b84) and the [Fomalhaut forecast](https://github.com/MounasCat/traffic-watch/commit/9e5e0b47c9b6dc57b45e5d508b0590d0597e18fc). None establishes complete daily coverage on an exclusive hostname. Keep this evidence separate from the verified daily panel.

| Published site | Month | What the owner shows | Use |
| --- | --- | ---: | --- |
| [张洪Heo](https://blog.zhheo.com/stats/) | 2026-11 | 53,182 PV | Independent publisher chart |
| [Fomalhaut](https://www.fomal.cc/site/census/) | 2026-11 | 26 under `pv_count` | Coverage unresolved, retain as a diagnostic |
| [GoodBoyboy](https://blog.goodboyboy.top/reports/) | 2023-08 to 2023-12 | Five rounded values | Exclude from exact-PV scoring |

## 核验依据

**张洪Heo** 在[网站首页](https://blog.zhheo.com/)公示京ICP备19051325号-2。博客统计页使用“站点的访问量与访客数”描述整站统计，图例区分访问量 (PV) 与访客数 (UV)。点击“月”时，[公开图表脚本](https://blog.zhheo.com/stats/stats.js?v=8e58272f)读取[近 12 个月的汇总](https://blog.zhheo.com/api/umami/trend.php?period=month)。响应中的 period 和 unit 都是 month。用 2026-11-01 对应的 pageviews 获取该月 PV。原始响应有连续 12 个自然月的月初标签，pageviews 之和与图表总计一致。2026 年 12 月仍在进行中，不能当作完整月份。

[日图](https://blog.zhheo.com/api/umami/trend.php?period=day)仅保留最近 30 天，取证时只覆盖 11 月最后六日。统计页和首页使用同一 Umami 站点标识，公开接口未按主机拆分。生成时间含 +08:00，统计查询切月所在时区未披露。该项支持站主自报月度对照，无法独立证明 11 月每天都成功采集。

**Fomalhaut** 的[公开文件](https://www.fomal.cc/census-data.json)与[站主部署版本](https://github.com/fomalhaut1998/fomalhaut1998.github.io/blob/d3822a29c7c427a49d61a5d2e25cd828bd922073/census-data.json)字节一致。部署文件明确 source 为 baidu-tongji，metrics 为 pv_count。[同作者主题的采集脚本](https://github.com/fomalhaut1998/hexo-theme-fomalhaut/blob/76e8c656825ae5ab2d041dbd29ec7294991e95e9/tools/update-census.js)描述了百度统计的月度查询方式，另一个[示例文件](https://github.com/fomalhaut1998/hexo-theme-fomalhaut/blob/76e8c656825ae5ab2d041dbd29ec7294991e95e9/source/census-data.json)标明 demo，已排除。

该部署文件声明的查询时间从 2022 年 9 月起，月表只列 2025 年 5 月至 2026 年 12 月。20 行合计 383，来源分组与地区分组分别合计 252,194 和 236,593。三组数据的时间覆盖不同，不能据此推算缺失量。主站还链接多个域名。无法证实月表完整覆盖首页域名或全部站点。保留冻结预测与公开图表数值以便审计，排除其真实全站 PV 资格。

**GoodBoyboy** 在报告中明确说明 2023 年 7 月中途更换统计系统。其余五张 Umami 截图虽列出日历日期，但 Views 仅显示千位缩写。逐张保留出处、SHA-256 和显示原文。没有按缩写补出整数。

## Replay

Run with Python 3.10 or later, using only the standard library.

```sh
python -m traffic_watch.owner_charts
python -m traffic_watch.owner_charts --download
python -m traffic_watch.owner_charts --images
python -m traffic_watch.owner_charts --zhheo-file /path/to/archived-month.json
```

The default verifies the included manifest, row digests and exclusions. It cannot independently validate the publisher without a source file. The download option checks the live blog legend, 12-month series and November count, then verifies the pinned Fomalhaut report. The live JSON changes when the publisher refreshes it. A changing retrieval timestamp or current-month count changes its raw SHA-256. The historical November count must match. If November rolls off the live chart, the archived-file option accepts the original response with its published digest. The image option checks links and bytes. Read each chart label visually.

Row SHA-256 is calculated from UTF-8 JSON containing only host, month and pageviews, with keys sorted, no whitespace and one final LF. Source hashes describe the original bytes. All references were checked on 2026-12-23 UTC. The publisher retains rights to its pages, scripts, charts and reports. This package includes citations and selected aggregate observations without redistributing those source files.
