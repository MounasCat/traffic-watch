# 数据来源与许可

这份清单覆盖默认实验、随包快照和演示数据。在线接口的临时查询结果按各服务的使用条款处理。统计值有不同的时间窗口和计量单位，引用时应保留来源、日期、口径与加工说明。

| 来源与署名 | 本项目的使用方式 | 许可或使用边界 |
| --- | --- | --- |
| [Wikimedia Foundation · Pageviews](https://dumps.wikimedia.org/other/pageviews/readme.html) | 汇总小时转储，用 API 时序训练和回放，保留时间戳与预测值 | Wikimedia Analytics 数据声明为 [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| [Numenta · NAB](https://github.com/numenta/NAB/tree/ea702d75cc2258d9d7dd35ca8e5e2539d71f3140) | 17 条 AWS 序列及标注窗口，用于告警评测 | 保留 [MIT 许可及版权原文](NAB-LICENSE.txt) |
| [Majestic · Majestic Million](https://majestic.com/reports/majestic-million) | 按域名筛选、提取名次与引用子网等列，压缩索引，并生成模型特征 | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| [Google · Chrome UX Report](https://developer.chrome.com/docs/crux/methodology#license) | 通过 [zakird/crux-top-lists 月榜镜像](https://github.com/zakird/crux-top-lists) 获取来源排名分组，按月筛选、聚合、压缩并计算特征 | Google 对 CrUX 数据集标明 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [Google CrUX 地区榜镜像](https://github.com/zakird/crux-top-lists/tree/main/data/country) | 2026 年 11 月 24 个地区及中国区 6 至 10 月来源档位，聚合根域、www 和子域的热度，保留高校主站月档 | Google CrUX，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 标注并加工，详见[地区评测](regional.md) |
| [Cisco Umbrella Top 1M](https://s3-us-west-1.amazonaws.com/umbrella-static/top-1m-2026-11-15.csv.zip) | 2026 年 11 月 15 日 DNS 热度，提取匹配数和主站最佳名次。[V32 实验](v32.md)另核对当月每周三、周日的主站名次，共八份榜单，未替换线上输入。DNS 查询不能视为页面访问 | 未附原始榜单。未确认开放再分发许可，公开发布或商业使用前须核实授权 |
| [ACPM 大众网站](https://www.acpm.fr/classements/united-web-sites-gp) 与 [专业网站](https://www.acpm.fr/classements/united-web-sites-pro) | 2026 年 11 月合计访问次数和 PV，逐条核对品牌统计范围 | 保留链接和原文摘要校验值。仅取无需登录的合计数，不含付费明细、商标图片或页面原文。未确认开放再分发许可 |
| [Common Crawl](https://commoncrawl.org/) 存档中的 [ACPM 公开月报](../data/studies/lean-archive.json) | 2026 年 5 月和 7 至 10 月，7 份榜单与 147 份品牌证据。保留月度 PV、统计范围核验结果、分段位置和校验值，仅用于跨月复核 | 未附页面或付费明细。存档可读取不表示原内容已授权再分发。详见[核验方法](lean.md) |
| [Jansen、Jung、Salminen (2022)，PLOS ONE，S1](https://doi.org/10.1371/journal.pone.0268212.s001) | 摘取附表 1–3 中的匿名编号、国家、GA 与 Similarweb 月均访问次数，重算误差和留出校准 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，题名和来源见[原论文](https://doi.org/10.1371/journal.pone.0268212)。仅此部分数据按该许可署名 |
| [Semrush](https://www.semrush.com/website/) 与 [Similarweb](https://www.similarweb.com/) 公开报告 | 保留小样本页面公开显示的舍入统计、响应摘要、取值状态和来源，仅用于[同月对照](provider-study.md) | 未附页面、用户轨迹或付费数据。未确认对商业使用或批量再分发的授权，项目查询不调用两家服务 |
| [Umami 公开报表](../data/studies/cn-months.json)和[独立检验样本](../data/studies/cn-external.json) | 官网、站主公开分享页与首页跟踪标识匹配后，按精确主机取北京时间整月及逐日合计。保留公开地址、摘要与聚合事实 | 非审计样本。未保留访问者信息和临时授权令牌。面板运营者各自管理访问与使用条件 |
| [V36 新站锁定与实测](v36.md#中文说明) | 129 个 Umami 完整站月。分别保存[首批](../data/studies/cn-followup.json)、[第二批](../data/studies/cn-transfer.json)和[补录](../data/studies/cn-backfill.json)的主机、日期与日值核验信息 | 只使用站主公开的分享和聚合事实。访问和引用遵循各站条款 |
| [V36 发布后复核](v36-validation.md) | 对齐站主公开的 Umami 主机、安装标识、地区、北京时间范围、月汇总与已报日值。缺日或零日仅作计数器诊断 | 保留来源链接和汇总证据，遵循原站条款。无访客级数据或访问令牌 |
| [GiWiFi Wiki](https://github.com/gaoajia/GiWiFi-Wiki/commit/5c3dc71e01fc3b30278691e5f1f1b80199b463ce) 与 [Simple Analytics](https://simpleanalytics.com/giwifi.iluoli.ren) | 2021 年 10 月至 2026 年 11 月的日、月对照，42 个有记录月份。按统计属性保留，当前首页无法访问 | 仅保存公开聚合事实与来源，按站主及服务条款使用。原站内容与数据不适用本项目 MIT 许可 |
| [PGSTY · GA4 screenPageViews](https://github.com/pgsty/pgsty.com/blob/f7e98f7e6bed673bb876bee63dd6188a091cb4a7/docs/impact-evidence/ga_monthly.csv) | 筛选 177 个完整月，按精确主机与月份重排，采用[站主的迁移去重规则](pgsty-months.md) | PGSTY 与创始人网站，[上游声明](https://github.com/pgsty/pgsty.com/blob/f7e98f7e6bed673bb876bee63dd6188a091cb4a7/LICENSE)及 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [Statcounter 公开项目清单](../data/studies/statcounter-projects.json) | 5 个站主链接的项目，按图表日期求和每日浏览量。保留日期范围、项目链接与摘要。查表省略 6 个全零月 | [Statcounter 条款](https://statcounter.com/about/legal/)及各站原条款。无访客数据或会话明细 |
| [方拓教育站](../data/studies/fangtuo-month.json)、[CUGER · 百度统计](cuger-months.md)、[Xuanwo · Plausible](plausible-months.md) | 分别对照累计差额、逐日图表和公开月报。计数覆盖由站主定义，域名过滤条件各异 | 只摘录必要的统计事实与校验资料，来源依各站条款 |
| [fengyifan.site 个人站 · Cloudflare Web Analytics](https://github.com/yifanfeng97/fengyifan-site/blob/07347a3af37cd374f48b46868926d5803bac40ea/site/src/data/visitors-daily.json) | 仅汇总三个月的[最终 UTC 日计数](../data/studies/yifan-months.json)，排除更换统计口径之前的月份及未知地区记录 | 依站主原条款，不随包提供地区明细，统计可能抽样 |
| [Playlist Out](playlist.md)、[张洪Heo](owner-charts.md)、[Nextfield](https://nextfield.top/analytics) | 分列 UTC 应用浏览量、站主图表和 Cloudflare 区域页面浏览量 | 各站原条款。应用或区域合计不赋给单一主机 |
| [中文独立站特征](small-snapshot.md) | 470 份首页及可用地图的聚合结构特征。目录用于发现网址，单站网页不随包分发 | Tim Qian 目录及分支附 [MIT 声明](CHINESE-INDEPENDENT-BLOGS-LICENSE.txt)。各站内容归原权利人 |
| [Common Crawl Host Graph](https://commoncrawl.org/web-graphs) | [2026 年 8 至 10 月图](../data/studies/small-graph.json)中的主机名次，仅用于对照实验 | [使用条款](https://commoncrawl.org/terms-of-use)，名次不代表 PV |
| [V35 新站公开计数](../data/studies/cn-verified.json) | [逐主机核对](v35.md#中文说明) 12 站 37 个整月与 1,124 个日值。另有 5 个依据上月数据推算的结果，与实测分列 | 仅收录公开地址、来源摘要与统计事实。访问和再利用须遵守各站条款 |
| [GovHK usage statistics](https://data.gov.hk/en-data/dataset/hk-dpo-govhkstats-govhk-utilisation) | 保留 Pageviews，规范化月份，去除重复的 2019 年 11 月和 12 月各一条。共 129 个月 | © The Government of the Hong Kong Special Administrative Region and the Digital Policy Office, via DATA.GOV.HK. The data remains subject to the [original Terms of Use](https://data.gov.hk/en/terms-and-conditions). |
| [內政部全球資訊網瀏覽次數統計](https://data.gov.tw/dataset/178165) | 114 年换算为 2025 年，取瀏覽量列，共 12 个月 | 內政部資訊服務司 [2026] [內政部全球資訊網瀏覽次數統計，2026-07-29 版] 此開放資料依政府資料開放授權條款 (Open Government Data License) 進行公眾釋出，使用者於遵守本條款各項規定之前提下，得利用之。[政府資料開放授權條款](https://data.gov.tw/license) |
| [中文网站历史月份](../data/studies/cn-history.json) | [V33 复核方法](v33.md#中文说明)沿用原计数器绑定，逐主机核对北京时间 2026 年 1–7 月的 45 条完整月报与 1,367 个日值 | 仅公开统计汇总及来源摘要。遵守各站点和公开面板的使用条款。过往月份不参与旧模型训练或新站留出评测 |
| [校园与产品网站补充](../data/studies/cn-extra-months.json) | [核对方法](v30-evidence.md)区分现场首页、官网与项目链接、仅项目源码三种绑定。记录 3 个精确主机的 5 个完整站月 | 不进入 V26 留出检验。校园项目与机器人队分站不能代表学校官网。产品网站不含应用内流量。数据沿用发布方条款 |
| [中文独立博客目录](https://github.com/timqian/chinese-independent-blogs)和[网站地图](monthly.md) | 目录用于发现站点。12 月提取同主机站点地图的去重网址数、内容路径和目录计数、首页内链数以及文件摘要 | 原始首页、地图与目录不随包分发。发布或商业使用前应复核各站条件 |
| [19 个社区的公开统计与主题列表](../data/studies/cn-communities.json) | 2026 年 12 月 21 日 UTC 采集各站 about.json 和 latest.json 的聚合计数，保留时间、链接与 SHA-256 | 仅分析公开计数，未随包附带主题正文、用户资料、帖子 ID 或原始接口响应。按站核实再分发及商业使用条款 |
| [V25 政府网站年报](../live/src/data/cn-reviewed.json) | 2025 全年，按站点保留 94 份年报的汇总字段、来源、页码和摘要，详见[核验方法](v25.md) | 原件由各发布机构管理，未随包分发。复用前请核实来源条款 |
| [高校分站补充](../data/studies/campus-scopes.json)和[国内网站披露](../live/src/data/disclosures.json) | 学校信息公开报告、SEC 文件和网站说明中的计数与短引文，详见[回测说明](cn-sites.md) | 保留统计范围和出处，公开披露不代表第三方审计或统一再分发授权 |
| [TOPlist 公开 RSS](https://www.toplist.cz/) | 651 个计数器的连续五日窗口。仅保存公开日合计，缺失数据留空。计数器可能只覆盖页面或合并多个站点 | 第三方统计，须核实再分发许可。来源 URL、时间和摘要见 data/studies/counter-days.json |
| [Tranco 7462X](https://tranco-list.eu/list/7462X) | 2026 年 10 月 31 日的法国样本与域名信号索引匹配结果 | 同下文 Tranco 使用边界 |
| [TabICLv2](https://huggingface.co/jingang/TabICL) | 使用 2026-02-12 回归模型做离线研究，仅保存本项目预测 | 模型卡标明 BSD-3-Clause，权重不随包分发 |
| [TOPlist](https://www.toplist.cz/) | 2026 年 12 月 17 日的分类页日内快照，仅读取公开站点的当日访问和浏览量 | 只用于日内换算压力测试，保留来源、抓取时间和校验值。未确认开放再分发许可 |
| [站长之家网站排行榜](https://top.chinaz.com/) | 原 97 个行业列表及补充的 45 个政府网站列表，仅摘录主机与分类对应关系和来源标识。记录见[原目录](../data/studies/directory.json)和[补充目录](../data/studies/precision-inputs.json) | 未确认开放再分发许可。仅用于本地研究，公开发布或商业使用前须核实使用条款和授权，必要时替换或移除 |
| [中国行政区划代码](https://github.com/modood/Administrative-divisions-of-China) | 使用 cities 和 areas 表对政府门户名称进行唯一匹配，仅保留命中的代码 | 项目采用 WTFPL，行政区划变动可能影响匹配 |
| [第三批地方政府网站年报](../live/src/data/cn-additional.json) | 2024 和 2025 年共 58 份。取自各地政府官网及[本溪](https://www.benxi.gov.cn/zw/zfwzjggz/ndbb)、[锦州](https://www.jz.gov.cn/zwgk/zfwzndbb1/n2025/xqwzndbb.htm)、[宁德](https://www.ningde.gov.cn/ztzl/zfwzgzndbb/)、[榆林](https://www.yl.gov.cn/zwgk/zfwzndbb/2025n/index.html)等年报目录 | 仅收录公示统计字段、原文链接和摘要。遵循各发布机关的公开信息使用要求，未附原文或站点标识图形 |
| [补充政府门户年报](../live/src/data/cn-supplement.json) | 25 份 2025 年报的事实字段、官方来源及摘要，单独作模型固定后的核对 | 按各发布机关的公开信息使用要求，不包含原始 PDF 和网页 |
| [Common Crawl Web Graphs](https://commoncrawl.org/web-graphs) | 2025 年秋季主机图与 2026 年秋季域名图，仅提取匹配项的两类排名及域名图主机数 | 保留来源和快照标识，参见[使用条款](https://commoncrawl.org/terms-of-use) |
| [GSA Site Scanning](https://digital.gov/guides/site-scanning) | 2026-11-30 存档，仅聚合网站地图条目 | 不随包分发原始扫描文件，外部网站内容权利另计 |
| [Wikidata](https://www.wikidata.org/wiki/Wikidata:Licensing) | P856 及英文维基百科词条对应关系 | 结构化数据 CC0 |
| [Wikimedia Foundation · Wikipedia Clickstream](https://meta.wikimedia.org/wiki/Research:Wikipedia_clickstream) | 2026-11 英文维基百科的 other-search 行，仅保留匹配的月度汇总值 | 按上游数据发布条款使用，保留来源与低频发布限制。未包含词条正文 |
| [CISA · .gov 数据](https://github.com/cisagov/dotgov-data/blob/main/LICENSE) | 筛选美国联邦政府域名并关联 DAP | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| [Digital Analytics Program](https://analytics.usa.gov/data/) | 提取主机维度的 30 天浏览量和访问次数，保存提取日期及聚合结果 | 官方提供数据下载并提示抽样限制。未在下载页确认涵盖全部内容的统一再分发许可 |
| [中国政府网站工作年度报表](../data/china/sources.json) | 摘录各政府门户和部门网站公布的年度指标，按网站标识码和年度去重并链接原文 | 未对各站原文、徽标或附件作统一授权判断。仓库不打包原始年报文件 |
| [Tranco](https://tranco-list.eu/) | [8PNVV](https://tranco-list.eu/list/8PNVV) 前 5 万排名、历史月榜和按域名匹配的聚合特征 | 榜单含多方数据，保留各自条款。未确认整个榜单具有统一的商业再分发许可 |

## 排名数据的使用边界

Tranco 的作者为 Victor Le Pochat、Tom Van Goethem、Samaneh Tajalizadehkhoob、Maciej Korczyński 和 Wouter Joosen。引用研究时请注明榜单编号、日期及[原始论文](https://doi.org/10.14722/ndss.2019.23386)。

Tranco 的来源说明列有 Cisco Umbrella、Majestic、Farsight、CrUX 和 Cloudflare Radar。其页面对 CrUX 的说明与 Google 当前数据集页面有差异，直接取自 CrUX 的数据和经 Tranco 获取的排名应分别核查。Cloudflare 对 [Radar API 数据](https://developers.cloudflare.com/radar/)标注 [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)。这项限制不能简单套用到整个项目，也不能忽略。

[MIT 许可](../LICENSE)适用于原创代码与随附的软件说明。第三方数据快照用于研究和展示，商业使用、镜像或批量再分发前，请核对具体版本及所需权限。授权范围不明确时，先取得许可，或移除相应快照及依赖它的派生产物，使用获授权的数据重新构建。免费访问本身不授予再分发权。

## 逐日浏览量面板

项目清单取自 [MediaWiki SiteMatrix](https://www.mediawiki.org/w/api.php?action=sitematrix&format=json)。[数据文件](../data/wiki/daily.json.gz)来自 Wikimedia Foundation 的 [Pageviews API](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/reference/page-views.html)，保留逐日汇总的用户浏览量，适用上表的 CC0 说明。各项目原始响应的 SHA-256、日期区间及覆盖数见[来源清单](../data/wiki/sources.json)。CrUX 特征使用 2026 年 9、10、11 月的全球榜单，按根域汇总来源的排名分组并计算三个月均值。

## 更新与复现

- 来源版本及数据切分见 [config.toml](../config.toml) 和[实验报告](report.md)。历史样本使用原始日期，线上新数据单独保存在部署数据库。
- 生成榜单的脚本见 [update-tranco.py](../live/scripts/update-tranco.py) 与 [update-reference-lists.py](../live/scripts/update-reference-lists.py)。更新快照时一并检查许可、月份、样本覆盖和字段含义。
- 第三方服务的 API 凭据由部署者管理。使用百度统计或 Similarweb 等数据前，应确认拥有对外展示权限。详见[部署说明](../live/README.md)。


[高校官网与分站](../live/src/data/cn-campus.json)另存原文摘录、PDF 页码与 SHA-256。只展示对应网站和原报告期，保留人次、次数、约数等原单位。新增记录按[复核说明](china.md)确认网址、日期和统计对象，不将学年访问量作为自然年 PV 训练标签。

[域名信号试验](reach.md)另使用 2026 年 6 至 11 月 CrUX 月榜并与域名图匹配。域名信号索引仅保存派生特征和匹配排名，来源网址和 SHA-256 与索引一并保存。

## V40 网页结构与站主核对

- **来源：深圳市应急管理局**。[官方图表](https://yjgl.sz.gov.cn/zwgk/xxgkml/sjfb/sjcx/tab3/)的 2026 年 10 月门户网站浏览次数只用于[非商业研究对照](v40-civic.md)。[版权保护条款](https://yjgl.sz.gov.cn/fzgn/bqbh/content/post_11467530.html)限制商业目的使用、转载、摘编和商业性网站链接。此项引用不在 MIT 许可内。未将图表、原文或整批数据加入产品、API 或 MCP 统计快照。商业再利用应排除该项引用和原站链接，或另获许可。

- [公开引用实验](v40-citations.md)保留 GitHub 检索的文件数、匹配的仓库主账号数，以及公开议题数和匹配的作者数。未收录账号名、代码片段或链接清单。引用量与 PV 不同，受检索上限影响。[只用首页的对照](v40-homepage.md)会在 Python 工具中附带公开代码检索的汇总计数。选择 `--github-links` 才会经本机 GitHub CLI 检索目标主机名。默认估算、在线接口和离线 MCP 不运行此检索。
- [五个新增公开线索和三个机构对照](v40-fresh.md)只保留首页和地图的结构摘要、引用计数、估值与未取到合格月报的原因。备案声明未经独立核验。
- [V40 采集口径](v40-protocol.md)和[软件下载站对照](v40-portal.md)记录了公开汇总的范围和局限。51.LA 的精确主机数、两个域名之和与整个统计项目分别核对。VisitorLoggerPro 的行计数与其他累计曲线分列。公开可见不等于获得再许可。来源页面、图表、统计实现和第三方数据各自适用原权利人与提供方条款。
- `cold-catalog.json` 包含从公开页面结构得到的归档估值、日期和来源标记。下载核对页另附两个已披露月报中的合计作为教学案例。项目不随包分发访客明细、登录凭据或原始网站响应。仅软件代码按 MIT 开放。
- 本地 URL 程序使用 36 个校准站的压缩参考表和更新节奏特征。它读取目标站允许访问的公开页面，不会读取该站统计报表。第三方数据再利用前请先核对各数据源条款。
