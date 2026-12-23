# PGSTY 公开月度页面浏览量

PGSTY 于 2026 年 10 月 3 日导出这批数据。[归档元数据](https://github.com/pgsty/pgsty.com/blob/f7e98f7e6bed673bb876bee63dd6188a091cb4a7/docs/impact-evidence/metadata.json#L2-L20)列出表 `ga.site`、`ga.metric_day` 和指标 `screenPageViews`。站方按完整主机名过滤，将每日 PV 相加，保留重复浏览。迁移重叠日按同主机同日取较大值，唯一一次发生在 2026 年 9 月 9 日的 `pgsql.cc`。每个主机单列，不合并子站或镜像。

[GA4 指标定义](https://developers.google.com/analytics/devguides/reporting/data/v1/api-schema)也涵盖应用屏幕浏览。网页归因依据是[站方口径](https://github.com/pgsty/pgsty.com/blob/f7e98f7e6bed673bb876bee63dd6188a091cb4a7/data/impact/data.yaml#L73-L89)与按主机名导出的月表。14 站还能在目标月底前查到匹配网址的网页统计配置，另两站为 `pg.center` 与 `pgsty.com`。站方未公开 GA4 原始 API 请求、报表时区或每日明细，无法逐事件区分网页和应用，也无法独立核验每日采集完整性。同步时间的 UTC+8 偏移只描述同步时刻。

[月表](https://github.com/pgsty/pgsty.com/blob/f7e98f7e6bed673bb876bee63dd6188a091cb4a7/docs/impact-evidence/ga_monthly.csv)共 239 条，按[主机清单](https://github.com/pgsty/pgsty.com/blob/f7e98f7e6bed673bb876bee63dd6188a091cb4a7/docs/impact-evidence/ga_sites.csv)核对记录天数。只收起止日分别为月初、月末且记录天数等于当月天数的 177 条，保留 16 个主机，最晚为 2026 年 9 月。未补齐缺月，未折算残月。`line` 对应原始月表行号，表头为第一行。[站方制表脚本](https://github.com/pgsty/pgsty.com/blob/f7e98f7e6bed673bb876bee63dd6188a091cb4a7/bin/import_impact.py#L119-L135)与月表同源。

## 国内站点的依据

两站均在目标月源码中配置了 Google Analytics 网页标签，并在页脚声明浙江备案。

| 主机 | 目标月 | 网页配置 | 备案声明 | 完整月数 |
| --- | --- | --- | --- | ---: |
| pigsty.cc | 2026-09 | [Hugo 配置](https://github.com/pgsty/pigsty.cc/blob/d745c1c68ab7686dfe9bd40a3d0e474993fb9868/hugo.yaml#L144) | [浙ICP备15016890号-2](https://github.com/pgsty/pigsty.cc/blob/d745c1c68ab7686dfe9bd40a3d0e474993fb9868/hugo.yaml#L274) | 52 |
| vonng.com | 2026-08 | [Hugo 配置](https://github.com/Vonng/vonng.com/blob/d7e89f8367fc64615e3f68fd50f929dae0e32d1f/hugo.yaml#L51) | [浙ICP备15016890-3号](https://github.com/Vonng/vonng.com/blob/d7e89f8367fc64615e3f68fd50f929dae0e32d1f/hugo.yaml#L213) | 33 |

备案信息来自网站声明，未向主管部门独立核实。整个样本含公司与创始人内容站，按一个关联发布组处理。主页抓取晚于统计月份，结果只支持回溯比较。

## 同一发布组的回溯检验

[预先确定的协议](https://github.com/MounasCat/traffic-watch/blob/c80a9f549c11d04959de1c9a8bf1efddace51091/docs/v36-protocol.md#earlier-ga4-months-from-one-publisher)要求每个主机只取最近一个完整月。[预测锁](https://github.com/MounasCat/traffic-watch/blob/e1d9ed4fc9f0ae6acfda9e5663a6e1fae2a9f1f5/data/studies/small-lock-ga-03.json)涵盖全部 16 个主机，7 月 3 个、8 月 2 个、9 月 11 个。网页快照采于 2026 年 12 月 23 日，日期特征仍按 11 月 30 日截止。模型的 11 月训练样本和网页快照均晚于目标月。整个发布组只计一个来源，不并入北京时间 11 月的陌生站检验或模型替换决策。

[完整结果](../data/studies/pgsty-results.json)中，V36 初版能给出 13 个点估计，只有 `silo.pgsty.com` 的误差严格小于 1.8 倍。多个无日期网站的训练组只有 6 个同类站，初版对它们给出相同的 30 天估值 8,113。最差的是 `tpme.vonng.com`，7 月按 31 天折算为 8,383，实测 154。

| 最近完整月 | 覆盖数 / 总数 | 严格命中数 | 中位倍数 | P90 倍数 | 最差倍数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| V36 初版 | 13 / 16 | 1 | 2.99 | 12.02 | 54.44 |
| V36 容量修订 | 13 / 16 | 1 | 3.01 | 11.91 | 53.96 |
| V36 链接权重实验 | 13 / 16 | 1 | 3.01 | 11.91 | 53.96 |
| 初版，单数据流 | 9 / 12 | 1 | 2.98 | 16.72 | 54.44 |
| 初版，多数据流 | 4 / 4 | 0 | 3.23 | 4.94 | 5.74 |
| 初版，显示 ICP | 2 / 2 | 0 | 2.82 | 2.95 | 2.98 |
| 可取相邻完整月的历史基线 | 10 / 16 | 9 | 1.31 | 1.66 | 4.02 |

初版有 3 次未估算。`doc.pgsty.com` 的首页带自动跳转，规范地址指向另一主机 `pgsty.pro`。`ddia.vonng.com` 和 `oink.pgsty.com` 的地图不满足冻结解析规则，首页也没有识别出日期或归档链接。三者仍计入分母。误差倍数取估算与实测中较大的数除以较小的数，分位数按绝对对数误差计算。无估值和零值不参与倍数计算，零值单列，本次没有零值。严格命中要求 `5 × 较大值 < 9 × 较小值`。

**相邻月基线需要额外历史信息。** 结构估值按 `round(30 天估值 × 目标月天数 / 30)` 折算。历史基线只用同一主机紧邻的上个完整月，按 `round(上月实测 × 目标月天数 / 上月天数)` 折算。两种方法共同覆盖 8 个主机，初版命中 0 个，历史基线命中 7 个。两家声明 ICP 的站点都有相邻月实测，历史基线均命中。

### 补充敏感性分析

在 `allMonthsSensitivity` 中重复使用每站同一份网页结构，按各月天数折算，查看历史波动对结论的影响。177 条主机月份中，初版覆盖 152 条、命中 39 条。相邻月基线覆盖 159 条、命中 131 条。长历史站的权重更大，177 条记录不能视为独立试验。报告同时保留单数据流、多数据流、ICP 和共同可算的分组。

## 离线复核

```sh
python -m traffic_watch.pgsty_months --check
python -m traffic_watch.pgsty_months --urls
```

第二条命令只列出固定版本的下载地址。将两个原始 CSV 保持原文件名及换行符放入同一目录后，用 `python -m traffic_watch.pgsty_months --cache 目录` 核对 SHA-256、主机覆盖、完整月份及每一项月度 PV。复核程序不发起网络请求。

```sh
python -m traffic_watch.pgsty_transfer --check
python -m traffic_watch.pgsty_transfer --check --cache .local/v36/actual-official/blind/docs
```

第一条命令使用仓库内的冻结特征重算五个结构模型。第二条仅在有原始快照时使用，`--cache` 指向按 SHA-256 命名的首页和站点地图文件目录。它会重新提取锁内 15 个有效首页和 10 份可用站点地图的特征，另一个主机保留未估算状态。原始网页不随仓库分发。两种方式都先验证预测锁和点估值，再载入整理过的月表。

数据来源为 PGSTY 及其创始人网站的公开汇总，采用上游 [CC BY 4.0](https://github.com/pgsty/pgsty.com/blob/f7e98f7e6bed673bb876bee63dd6188a091cb4a7/LICENSE) 许可。Traffic Watch 筛选完整月份、按主机与月份编排并增加原表行号，保留[许可条款](https://creativecommons.org/licenses/by/4.0/)。
