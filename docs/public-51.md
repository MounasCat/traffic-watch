# 51.LA · Domain and project reports

The [BYR.WIKI forecast](https://github.com/MounasCat/traffic-watch/commit/7adfc1aba2bb334d634a7f0db696f925fa515c06) was fixed before disclosure of the November counts. The public reports are **separate diagnostics**. They establish how many pageviews the analytics counter attributed to an exact hostname. Evidence for all-page coverage and the reporting time zone remains incomplete.

| November 2026 | Tracked host PV | All hostnames in domain panel | Project trend PV | Listed hostname count |
| --- | ---: | ---: | ---: | ---: |
| [byr.wiki](https://v6.51.la/s/jad3qpc7hrRIDA4) | 2,352 | 2,352 | 2,351 | 1 |
| [webgis.negiao.cn](https://v6.51.la/s/mgk5Bj40SftrO77) | 15,623 | 20,060 | 20,059 | 210 |

## 如何理解这三列

1. 在 51.LA 的“受访域名”中只取完整主机名匹配的那一行，核对逐日 PV 之和与其相等。没有自动合并 www、别名或其他子域。
2. “受访域名”表头给出所有主机合计。WebGIS 表格有 210 项，只读取包含目标主机的前 100 项。表头总计由服务直接返回。
3. “周月分析”中的“浏览量(PV)”为项目月表，另用项目趋势逐日值验证。不以会话、访客或 IP 代替 PV。

BYR.WIKI 的 11 月逐日结果均为正。11 月 15 日域名表显示 136，项目趋势为 135。其余 29 天逐日一致。WebGIS 在 11 月 15 日的目标主机记录为零。两项的域名表头总计和项目趋势均相差一次。保留来源差异，不替换原值，也不据此断定平台中断。

**北邮人导航** 在 [2026 年 7 月 1 日的公开源码](https://github.com/byrwiki/byrwiki/tree/d1aabfbb4bbb1f8d5154fe9df22682f32635c877)中以 [CNAME](https://github.com/byrwiki/byrwiki/blob/d1aabfbb4bbb1f8d5154fe9df22682f32635c877/CNAME) 指向 byr.wiki。[网站首页](https://github.com/byrwiki/byrwiki/blob/d1aabfbb4bbb1f8d5154fe9df22682f32635c877/index.html)包含 51.LA 统计脚本、初始化语句和“网站数据”公开链接。[下一次变更](https://github.com/byrwiki/byrwiki/commit/f7ed6f237900c56b6b959bfe7d7577d45d6b69b3)发生在 12 月 11 日。历史输入由改版前的仓库文件重建。没有独立的线上部署日志。

改版前仓库共有 7 个用户可见 HTML 和 8 个本地 JS 文件，仅 index.html 出现 51.LA 标记。[站点地图](https://github.com/byrwiki/byrwiki/blob/d1aabfbb4bbb1f8d5154fe9df22682f32635c877/sitemap.xml)中的另一条路径 liuyan.html 没有该标记，地图采用 HTTP，估算时沿用同源 HTTPS 要求并排除该地图。域名表中没有单列 www.byr.wiki 或 so.byr.wiki。外部脚本是否额外注入计数器无法从这些文件确认。以上证据不足以推断 51.LA 覆盖所有路径。北邮人导航是中文导航站，不能作为北京邮电大学官网样本。

**WebGIS** 的[站主说明](https://github.com/NEGIAO/WebGIS-Dev/blob/ba2f0dc9d44c300f71b8c98b6af7ec19b43bfd8b/README.md)列出主站、公开统计及排除镜像和 API 的口径。[前端统计脚本](https://github.com/NEGIAO/WebGIS-Dev/blob/ba2f0dc9d44c300f71b8c98b6af7ec19b43bfd8b/frontend/public/min-enhanced.js)开启 hashMode。域名报表包含多个主机，项目数字不能替代特定主机实测。

## Reproduction

Use Python 3.10 or later. No external packages, account credentials or web browser are required.

```sh
python -m traffic_watch.counter_51
python -m traffic_watch.byr_archive
python -m traffic_watch.counter_51 --download byr.wiki --month 2026-11
python -m traffic_watch.counter_51 --download webgis.negiao.cn --month 2026-11
python -m traffic_watch.byr_archive --download
```

Offline commands verify the manifest, dates, aggregate checksums and recorded scope. Downloads replay only the named public report and stop on a denial or a password requirement. They make separate, rate-limited requests for the monthly project table, the exact-domain row, its per-day breakdown and the project trend. Access and historical retention can change. The archive option checks the pinned code bytes and literal tracking markers without executing website code.

In public-51.json, projectMonths contains 23 reported months for BYR.WIKI (January 2025 through November 2026) and 11 for WebGIS (January through November 2026). The running month and the potentially incomplete WebGIS startup month are excluded. Only auditedMonths has a matching exact-domain check. Repeated months do not increase the number of independent sites.

Checksums use UTF-8, sorted JSON keys, no whitespace and one final LF. The monthly projection is the object with keys host and projectMonths. The daily projection contains host, month, daily and propertyDaily. Each daily field maps a full ISO date to the original integer PV. Timestamps in public source code, HTTP headers and analytics widgets do not establish the day boundary applied by the vendor. No timezone conversion or UTC+8 claim is made.

Data attribution belongs to BYR.WIKI and NEGIAO’s WebGIS through the 51.LA public reports. The publishers retain their own terms. A public dashboard does not establish an open data license. The archive references the [MIT-licensed BYR.WIKI source](https://github.com/byrwiki/byrwiki/blob/d1aabfbb4bbb1f8d5154fe9df22682f32635c877/LICENSE), © 2016 BYR Wiki. The package omits original web pages, scripts, visit logs and browser sessions.
