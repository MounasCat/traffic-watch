# Xuanwo 公开的 Plausible 月度浏览量

`xuanwo.io` 在 2026 年 11 月记录了 **2,227 PV**。仅凭页面结构，V36 初版估算为 350，误差 6.36 倍。使用该站公开的 10 月逐日 PV，提前锁定的星期基线为 1,733，误差 1.29 倍。两种方法所需的信息不同。

这是一个中英双语博客。采集时首页标记语言为 `en-US`，包含中文文章，未见 ICP 备案声明。数据按一个网站属性单列，不并入国内陌生站主样本，也不用于训练和版本选择。

## 先固定预测，再查目标月

1. 按[补充协议](https://github.com/MounasCat/traffic-watch/blob/a1058e604aeed8e4bb846f4bf4959230a43799d6/docs/v36-protocol.md)，在任何 PV 查询前保存[结构预测](https://github.com/MounasCat/traffic-watch/blob/a1058e604aeed8e4bb846f4bf4959230a43799d6/data/studies/small-lock-plausible-01.json)。首页采于 12 月 23 日，日期特征截止 11 月 30 日，未取得合规的站点地图。这是事后固定输入的回测，网页可能已变化。
2. 只查询 10 月，连续 31 天合计 1,783 PV，单独的月总查询与之相符。用 [`previous_month.project`](../traffic_watch/previous_month.py) 将最后四周按从旧到新的 1、1、2、4 加权，按星期对齐 11 月的 30 天，保存[第二份预测锁](https://github.com/MounasCat/traffic-watch/blob/83ff934926a5eb6de5b14796890dfcba6f29a09d/data/studies/plausible-prior-01.json)。
3. 第二次锁定后查询 11 月独立月总与逐日序列。再查询截至该月的 12 个完整自然月，一次按日、一次按月。两份长区间响应和四份单月响应在所有重叠日期和月份上均一致，来自同一统计服务。

| 11 月方法 | 估计 PV | 误差倍数 | 严格小于 1.8 倍 |
| --- | ---: | ---: | --- |
| V33 | 未估算 | — | 缺站点地图 |
| V34 | 372 | 5.9866 | 否 |
| V36 初版 | 350 | 6.3629 | 否 |
| V36 容量修订 | 394 | 5.6523 | 否 |
| V36 链接权重实验 | 517 | 4.3075 | 否 |
| 10 月实测的星期基线 | 1,733 | 1.2851 | 是 |

在[回放结果](../data/studies/plausible-months.json)中，`checks.target` 每个主机只评一次。误差倍数取估算和实测中的较大值除以较小值，严格命中要求 `5 × 较大值 < 9 × 较小值`。未估算记录保留在覆盖分母内。零值不参与倍数计算，本次没有零值。

## 统计边界

[站方说明](https://github.com/Xuanwo/blog/blob/0cacf9ae1c01fa1ae6eae2ee43894bc278332732/content/2020/17-privacy.md)明确链接到[公开面板](https://plausible.io/xuanwo.io)。采集时该面板允许未登录查看，角色为 `public`，属性为 `xuanwo.io`，未启用合并视图或指定分群。首页的 `https://plausible.io/js/plausible.js` 脚本也声明了同一 `data-domain`。这可以确认站方使用的统计属性，无法独立确认其所有事件来自唯一主机、所有页面均完成埋点或所有浏览器均上报。

[面板脚本](https://plausible.io/js/dashboard-8457c298421ca20f5950923d86acd4e2.js?vsn=d)将 `pageviews` 显示为 Total pageviews。采集仅使用公开报表的页面浏览量，未查询访客数、会话数、单页明细或访问者资料。面板原生统计开始日期为 2020 年 12 月 1 日。本次请求关闭导入数据与对比，不设置筛选，单月汇总响应也确认 `imports_included=false`。六份响应的有效起止时间均为首日 00:00:00 至末日 23:59:59，UTC+08:00。报告按固定偏移记录，不推断账户的命名时区。

面板脚本按属性构造只读报表查询 `POST /api/stats/xuanwo.io/query/`。日期以 `date_range` 的一对本地日期指定，`metrics` 仅含 `pageviews`，`filters` 为空，`include.imports` 关闭。月总的 `dimensions` 为空，逐日和逐月序列分别按 `time:day` 和 `time:month` 分组。使用公开面板支持日、月两种粒度的自定义窗口。归档包含有效日期标签和匿名总量，没有补齐缺日或拆分残月。

## 历史波动

12 个月共 **72,633 PV**，逐月总数与 365 天日表分别相符。站点下的 `months` 按年月索引，`days` 为该月天数，`pageviews` 为月总，`daily` 从 1 日顺序排列。

| 月份 | PV | 月份 | PV |
| --- | ---: | --- | ---: |
| 2025-12 | 3,897 | 2026-06 | 1,824 |
| 2026-01 | 8,691 | 2026-07 | 2,253 |
| 2026-02 | 6,812 | 2026-08 | 1,980 |
| 2026-03 | 32,801 | 2026-09 | 1,985 |
| 2026-04 | 5,509 | 2026-10 | 1,783 |
| 2026-05 | 2,871 | 2026-11 | 2,227 |

`checks.history` 只评截至 2026 年 10 月的 11 个月。沿用同一份后采集的结构特征，按 `round(30 天估值 × 当月天数 / 30)` 折算，V36 初版命中 0/11。在波动最大的 3 月，结构估计只有 362 PV。作为历史对照，`previous` 只用紧邻的上月日均值，按 `round(上月 PV × 当月天数 / 上月天数)` 折算，10 个可算月份命中 6 个，最差误差 5.76 倍。该对照与 11 月锁定的星期基线分开，重复月份也不能代表不同站点。

## 离线复核

```sh
python -m traffic_watch.plausible_months --check
python -m unittest discover -s tests -p test_plausible_months.py
```

第一条命令校验两份锁的 SHA-256，从冻结的网页特征复算结构预测，从 10 月序列复算星期基线，再核对全部日表、月表、摘要和回测指标。复核只读本地文件。

如持有当时的原件，可再运行完整复核。以下路径为采集机示例。

```sh
python -m traffic_watch.plausible_months --check --cache .local/v36/alternate-analytics
```

缓存根目录存放以 SHA-256 命名的六份原始 JSON 响应和面板脚本，子目录 `docs/` 存放以摘要命名的站点首页。缓存中的 `plausible-xuanwo.io.json` 是匿名面板元数据摘录。其 `source`、`url`、`at`、`sha256`、`js`、`jsSha256` 对应站方声明、面板网址、采集时间、面板原件摘要、脚本网址及脚本摘要。`meta` 取自面板 `#stats-react-container` 的公开属性，去掉 `data-` 前缀，保留域名、时间偏移、原生起始日、公开角色、登录状态、合并和分群状态。复核会核对这份摘录，不重新生成动态面板 HTML。原网页、脚本与未整理的响应不随仓库分发。第三方内容权利归站方及其服务商。
