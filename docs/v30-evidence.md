# V30 校园与产品网站月度 PV 补充

[English summary](#english-summary)

2026 年 12 月 22 日 UTC 新核对了 **3 个主机、5 个完整站月、152 个站日**。每个月都按北京时间从月初零时到下月零时前一毫秒统计。只筛选表内的主机名，包含计数器记录的所有路径。日值全部为正，每个月的日值合计都与独立取得的整月 PV 一致。

| 主机与站主公开面板 | 2026 年 6 月 | 7 月 | 11 月 | 统计范围 |
| --- | ---: | ---: | ---: | --- |
| [bnbutech.cn](https://cloud.umami.is/share/ObjV428L9D0EjU99/bnbutech.cn) | 772 | 1,111 | — | BNBU 手册，校园生活指南独立项目 |
| [vinci.sdut.edu.cn](https://umami.tungchiahui.cn/share/JlYvq49pa9OzuAma) | — | — | 5,831 | 山东理工大学 Vinci 机器人队分站 |
| [www.moecard.app](https://cloud.umami.is/share/SPo4BlDtkOUgzUTT/www.moecard.app) | 188 | 210 | — | MoE Card 产品网站，不含应用内使用量 |

破折号表示本次没有纳入该月，不能按零处理。两个校园项目都不能代表大学官网。商业产品网站提供中英文页面和付费订阅，境内归属未核实。计数器可能遗漏未埋点页面或被拦截的访问，也可能计入机器人访问。

## 核对依据

- **BNBU 手册**。采集时无法访问项目首页。改用同一个固定版本的[域名声明](https://github.com/TurboHK/BNBUHandbook/blob/770400af56ddfaca89524d6adbe6917cca001f28/docs/public/CNAME)、[VitePress 跟踪配置](https://github.com/TurboHK/BNBUHandbook/blob/770400af56ddfaca89524d6adbe6917cca001f28/docs/.vitepress/config.mjs)和[中文首页统计链接](https://github.com/TurboHK/BNBUHandbook/blob/770400af56ddfaca89524d6adbe6917cca001f28/docs/zh-cn/index.md)，与站主公开面板的统计 ID 和主机名逐项核对。披露单独标明“源码绑定”。8 月只有 25 个日值，未采用。
- **Vinci 机器人队**。[分站首页](https://vinci.sdut.edu.cn/)上的统计脚本与[项目公开的面板链接](https://github.com/SDUTVINCI/sdutvinci_web/blob/a777e45d452c471b74ae99040fd3670bf0cfa110/app/pages/contact/index.vue)匹配。[V26](v26.md) 核验时整月逐日请求超时。后续在相同主机与时区下分两段取得日值，11 月 1 至 15 日共 2,262 PV，16 至 30 日共 3,569 PV，合计 5,831 PV。校验程序检查两段边界以及每个日期，禁止间隔、重叠和同一日期重复。没有使用包含镜像的未过滤总量。
- **MoE Card**。[产品首页](https://www.moecard.app/)同时公开跟踪脚本和面板链接。6、7 月补录到同一主机名和统计 ID，保留 V26 收录的 10 月 133 PV。11 月只有 29 个日值，不补齐，也不挪用其他月份。

## 查询与回放

[研究输入](../data/studies/cn-extra-months.json)保存主机、公开来源、统计参数、响应 SHA-256 摘要和逐日合计。[披露数据](../live/src/data/cn-extra-months.json)只展示五条新增的主机与月份组合。查询库共 30 个计数器站点、127 个完整站月。固定在 2026 年 11 月的接口只对机器人队主机返回本次新增的观测。查询学校主站、别名或文章路径都不会继承分站的数值。

**这五个站月全部排除在 V26 训练与留站检验之外。** 两例有连续月份，可复用既有的上月星期加权方法。只用 6 月日值估计 7 月，BNBU 手册从上月的 772 PV 推算出 879 PV，公开数为 1,111 PV。MoE Card 从 188 PV 推算出 225 PV，公开数为 210 PV。两例都需要上月历史，不能用来说明只输入网址时的估算精度。

在项目根目录运行以下命令。

```sh
python -m traffic_watch.cn_extra_months --check
python -m traffic_watch.cn_external --check
python -m unittest tests.test_cn_extra_months
node --test live/test/cn-extra-months.test.mjs
python -m traffic_watch.sitemap_month https://vinci.sdut.edu.cn/
```

第一条命令离线核对来源格式、主机、日期、逐日和整月总量，并重建五条披露与随包结果比较。省略 `--check` 可重新生成披露文件。第二条命令独立复现 V26 结果。

若有采集时的原始文件，在第一条命令后加 `--cache 目录`，每个文件用响应正文的 SHA-256 命名，无扩展名。完整核对涉及 6 份站点与项目材料、5 份整月响应和 6 份逐日响应。仓库未附原始文件和临时面板上下文。无缓存时，只能验证随包数据的一致性。采集时读取的公开面板绑定关系不会在离线运行时重新向网站请求。来源可能变动，第三方资料沿用发布方条款。

## English summary

This supplement adds five complete calendar months across three exact hosts, covering 152 positive daily counts in Asia/Shanghai. Each series reconciles to a separate monthly counter response. The public dashboard links in the table lead to the publishers' own statistics.

- The BNBU Handbook recorded 772 PV in June and 1,111 in July 2026. Its homepage was unreachable at collection time. The published CNAME, VitePress tracker configuration and homepage dashboard link match at one pinned revision.
- Shandong University of Technology's Vinci robotics team recorded 5,831 PV in November. Two consecutive daily series covering November 1–15 and 16–30 totalled 2,262 and 3,569 PV respectively. These figures cover only the team subdomain. Neither campus project measures a university homepage.
- MoE Card recorded 188 web PV in June and 210 in July. The October observation remains unchanged. November was incomplete. App usage is excluded and mainland ownership is unverified.

Counter lookups are direct observations. These five months do not change the V26 training pool, held-out sample or accuracy metrics. The two July replays require June history. Run `python -m traffic_watch.cn_extra_months --check` to reproduce the published rows offline. The optional `--cache` argument also verifies response digests, ownership evidence and individual dates against original files named by SHA-256.
