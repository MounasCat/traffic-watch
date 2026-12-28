# V40 · How long does one traffic estimate stay useful?

[中文结果](#跨月核对) · [Study rules](v37-protocol.md) · [V40 release](https://github.com/MounasCat/traffic-watch/releases/tag/v40) · [Submit a site without disclosing traffic](https://github.com/MounasCat/traffic-watch/issues/23)

[Try an estimate over 13 months](https://traffic-watch.verdantelm2048.chatgpt.site/en/stability?via=github) · [逐月核对中文页](https://traffic-watch.verdantelm2048.chatgpt.site/stability?via=github)

**A fixed daily rate cannot explain all the months we saw.** Of the 38 historical sites with at least two complete months, 13 changed so much that even the best single daily rate, chosen separately for each site with hindsight, would miss the strict 1.8× target in at least one month. Across the 238 observed site-months it must miss at least 27. This bound only applies to estimates that change with month length alone.

For instance, the website `teek.seasir.top` recorded 2,021 pageviews in October and 6,789 in November. Its daily rate rose 3.47×. The model sees one later snapshot of the site's layout. It has no way to date such a jump from month length.

## Matched historical checks

These are existing public observations of **45 hosts** spanning November 2025 through November 2026. Of the 585 possible host and month pairs, 238 have a verified whole month. All 7,247 daily counts are positive and reconcile to their respective monthly totals. We compared the archived digests and bodies of 238 monthly and 239 daily responses, including one split series. The other 347 pairs remain unavailable. The archive favors sites with continuous reporting. Script blocking and gaps within a day may still affect counts.

For each host, use the published November 2026 integer multiplied by days in the month and divided by 30. Round once, with exact ties to even. A hit requires `5 × max(point, observed) < 9 × min(point, observed)`. A missing estimate counts as a miss when a report exists. A missing report gets no score.

Each cell below gives **V37 primary / V38 cadence / V40 activity** hits over the same observations. The 36 development sites use domain exclusion. All nine transfer sites sit outside that training panel. Selection used these historical results. The pages were captured later than the months being scored.

| Calendar | Development hits | Sites | Transfer hits | Sites |
| --- | ---: | ---: | ---: | ---: |
| 2025-11 | 1 / 2 / 2 | 4 | 0 / 0 / 0 | 1 |
| 2025-12 | 0 / 0 / 0 | 3 | 0 / 0 / 0 | 1 |
| 2026-01 | 2 / 2 / 1 | 4 | 0 / 0 / 0 | 2 |
| 2026-02 | 1 / 2 / 2 | 4 | 0 / 0 / 0 | 2 |
| 2026-03 | 4 / 3 / 3 | 8 | 0 / 0 / 0 | 1 |
| 2026-04 | 6 / 5 / 6 | 9 | 0 / 0 / 0 | 2 |
| 2026-05 | 6 / 7 / 6 | 10 | 0 / 0 / 0 | 2 |
| 2026-06 | 12 / 14 / 12 | 21 | 0 / 0 / 0 | 3 |
| 2026-07 | 11 / 11 / 12 | 22 | 0 / 0 / 0 | 5 |
| 2026-08 | 11 / 12 / 11 | 23 | 0 / 0 / 0 | 5 |
| 2026-09 | 13 / 14 / 15 | 23 | 3 / 3 / 3 | 5 |
| 2026-10 | 19 / 20 / 20 | 26 | 4 / 3 / 4 | 7 |
| 2026-11 | 23 / 24 / 24 | 36 | 4 / 4 / 6 | 9 |

**Before November 2026**, the transfer group has just 36 observations on nine hosts. The primary and V40 each hit seven. One host contributes ten older observations. Giving each host equal weight by averaging its own hit rate yields 32.22% for both models. The ICP-marked transfer subset consists of just two sites, with five earlier observations from one and one from the other. The primary and V40 each hit one of those six observations. No official registry lookup is implied. Changing the model on these results alone would have little support.

### Reproducing the bound

For observed integer PV `A`, the lowest admissible prediction is `floor(5A/9) + 1` and the highest is `floor((9A−1)/5)`. Expand both ends by half a pageview and divide by calendar days. Counting the largest overlap of those closed intervals gives an upper bound on how many months any constant daily rate can hit. This permits either direction for rounding ties and can overstate the achievable number. It makes no claim about models that observe contemporaneous changes.

From a checkout containing this supplement, run the following commands using the [development dependencies](../requirements-dev.txt). They need no browser, credentials or live counter.

~~~sh
python -m traffic_watch.cold_calendar --rows
python -m traffic_watch.cold_calendar --web
python -m traffic_watch.cold_followup
~~~

The [calendar replay](../traffic_watch/cold_calendar.py) checks fixed forecast digests and uses the [existing eight-source verifier](../traffic_watch/week_replay.py) for hostname, tracker, time boundaries and daily sums. The first command prints a JSON report with per-month coverage, median, P90, exclusions and paired observations. Remove `--rows` for a summary. The `--web` flag rebuilds the [interactive subset](../live/src/data/cold-calendar.json). It drops seven hosts with just one calendar. In this subset V37 hits 115 of 231 months and V40 hits 122. Even choosing an integer 30-day point for each of the 38 sites with hindsight reaches only 204. The [interactive test](../live/test/stability.test.mjs) checks this by enumerating the admissible range. Repeated observations count individually here. The [follow-up check](../traffic_watch/cold_followup.py) reproduces the public estimates and checks every lead has an exclusion. The raw response cache remains local. Access notes describe checks on December 27, 2026.

## 跨月核对

2025 年 11 月至 2026 年 11 月，45 个旧站共有 585 个可能的站月，238 个站月的 7,247 条逐日记录与独立月总数相符，347 个站月缺少合格记录。只使用北京时间、同一跟踪器、单一主机全部已埋点路径的整月数字。每个自然日都有正值的要求会偏向持续活跃的网站。以上是已知历史数据的回放，无法推断无公开统计页的新站误差。

- **网页试算**　去掉只有一个月记录的 7 个站，留下 38 个站的 231 份月报。其中主估值达标 115 份，实验值达标 122 份。把每站可选的整数估值穷举一遍，事后最多达标 204 份。站月数不等于独立网站数。
- **跨月变化**　对每站分别选一个固定日均值，只按每月天数缩放。即使看过全部答案，有多月数据的 38 站中也有 13 站无法每月都严格低于 1.8 倍。全表至少漏掉 27 个站月。这个限制不适用于能观察同期变化的算法。
- **同站重复**　表中按 V37 主估值、V38 更新节奏实验、V40 活跃度实验的顺序列出命中数。去掉基准月后，开发组 29 个站有 157 个站月，命中 86、92、90 次。迁移组 9 个站有 36 个站月，命中 7、6、7 次。只有两个迁移站有首页备案标记和更早月报，分别贡献 5 个月和 1 个月，两种主要比较方法都只命中 1 次。
- **边界判定**　先把发布时的整数估值乘以天数再除以 30，四舍六入五取偶。用整数判断，正好 1.8 倍算未中。开发组 5 月的一例，未取整时误差 1.79987 倍，向用户显示的 1,843 与实测 3,318 相差 1.80033 倍，应算未中。

## Further checks

[Two host filters on one counter](v40-directory.md#one-property-two-host-filters) · [八个地址的追踪结果](v40-directory.md#中文结果)

[Issue references across 13 months](v40-controls.md) · [九站的 43 份补充月报](v40-controls.md#中文结论)

[What happens when some dates have no pageviews?](v40-inclusion.md) · [小站为什么会漏掉](v40-inclusion.md#小站为什么会漏掉)

[Four additional publications](v40-source-notes.md#what-the-four-reports-actually-cover) yielded four estimates and no eligible outcomes. [四站揭晓记录](v40-source-notes.md#揭晓记录)与以下 16 个公开线索分开统计。

## Sixteen public leads after release

**No additional qualifying month.** The [screening log](../data/studies/cold-followup.json) retains 13 estimates and three abstentions. Five captured homepages displayed filing markers. These leads came from publisher code, documentation or publicly linked sites. They remain separate from the 177 owner invitations and the released 564-host checker.

| Batch | Original commit | Leads | Points | Homepage ICP | Result |
| --- | --- | ---: | ---: | ---: | --- |
| 07 | [2d5f758](https://github.com/MounasCat/traffic-watch/commit/2d5f758136da4a55d8b81883427c81b5b545baf0) | 7 | 4 | 1 | A dashboard denied collection, a second named a different domain and the rest lacked verifiable access, tracker or live link. |
| 08 | [c7848a9](https://github.com/MounasCat/traffic-watch/commit/c7848a9c63ca71dc8229da298d53517f74165182) | 1 | 1 | 0 | A daily sum, eight zeros and no independent monthly total. |
| 09 | [6d386f7](https://github.com/MounasCat/traffic-watch/commit/6d386f7ffff8df52c6c29aec1fe90b8b20062dcd) | 2 | 2 | 0 | [First known implementation in December](https://github.com/Hiohk/Hiohk.github.io/commit/53385f6ed280ae13c245b7b0602ba40d7c9d5927) or only rolling windows. |
| 10 | [a906152](https://github.com/MounasCat/traffic-watch/commit/a90615255d57038312ab2ad6d80a6330f5d385f4) | 3 | 3 | 2 | The stats host disallowed collection, a weekly chart loader returned HTTP 403 and the last site restricted AI collection. No chart data requested after those checks. |
| 11 | [b68ffe4](https://github.com/MounasCat/traffic-watch/commit/b68ffe47c23c756ba4b25dc768a8ec40d16c22e2) | 3 | 3 | 2 | Content statistics, a feed reader or a mid-month installation. |

[One publisher](https://github.com/jiakezhu/jiakezhu.github.io/blob/de550306a11214dfad4f9d89b55ae55640f9b425/README.md#L251-L262) shared a [Cloudflare Web Analytics snapshot](https://github.com/jiakezhu/jiakezhu.github.io/blob/5f6eda0aa7f2df70250cf5d46821f7dad0b73105/visits.json). The 30 Shanghai days sum to **175 PV**. The locked primary point of 764 overestimates that sum by **4.37×**. Cadence gives 867 and activity 929. The [publisher's calculation](https://github.com/jiakezhu/jiakezhu.github.io/blob/de550306a11214dfad4f9d89b55ae55640f9b425/scripts/site-visits.mjs) uses a rolling, partly complete day in its detail window. Treat the November daily sum as a secondary comparison. Pass `--snapshot visits.json` to the second command to check that exact file locally.

发布后另查 16 条公开线索。13 个站有估值，3 个拒估，5 个采集首页能读到备案声明。一个中文个人站的逐日合计为 175 PV，主估值 764，高估 4.37 倍。这个站未见备案，8 天为零，缺少可独立核对的自然月总数。其他线索的缺测原因逐一保留，未把任何一项填进无公开统计页的站主盲测。以下保留公开锁定预测时的说明。

## Public candidates 07

[All primary and cadence estimates](../data/studies/cold-lock-07.json) · [Activity estimates on the same pages](../data/studies/cold-activity-07.json)

| Site and discovery link | Primary | Cadence | Activity | Initial finding |
| --- | ---: | ---: | ---: | --- |
| [blog.tsh520.cn](https://github.com/tianshihao2003/dumplingandcakeblog/blob/f55868f2e973769d784ad642da758f43be568d57/src/config/footerConfig.ts#L57) | 8,169 | 8,190 | 7,424 | ICP declaration and a locally served analytics script. Require a matching public link, explicit analytics origin, tracker and domain. |
| [www.eksnotebook.com](https://github.com/sstilman/notebook/blob/9bb9931d566bfbd9e4e6bc13dc35e01a81f87985/docusaurus.config.ts#L233) | — | — | — | ICP in source only. Access rules unavailable. A previously failed lead. |
| [yaoxi.wiki](https://github.com/yaoxiovo/yaoxi-ovo/blob/e2152fa126c60a7a0b2bd1fad91c4b2556b4e298/index.html#L612) | 167 | 169 | 155 | Public link. No verified filing. |
| [meisijiya.site](https://github.com/meisijiya/meisijiya.github.io/blob/e8425f6f735faafe5bf5eb914c3eacc26a0cb3bd/tongji/index.html#L240) | 223 | 194 | 229 | A linked statistics page. Check the live link independently. |
| [wty-yy.github.io](https://github.com/wty-yy/Blog-SourceCode/blob/9ebaec65c576619eb71ba4946d940b03d9266510/_config.fluid.yml#L335) | — | — | — | Redirect on the access rules. |
| [carlosme.fun](https://github.com/ChinaCarlos/carlos-blog/blob/eb66d2b7cb3f848f59901c81065fff27d934e76f/.vitepress/theme/components/SkyHome.vue#L45) | — | — | — | Thin homepage. Preserve refusal. |
| [zyt0002.github.io](https://github.com/zyt0002/zyt0002.github.io/blob/57f95d4339a79943c5c2f805374b8721ddcd7588/js/app.js#L714) | 147 | 155 | 165 | Site script in source. Require the live page to offer the same public share. |

The collector retried a failed DNS resolution for blog.tsh520.cn using an exact-host public HTTPS request through the environment proxy. Its initial failure remains recorded. None of the seven target reports was requested in this pass before publishing these numbers. Do not convert refusals to zero. Require a publisher-authorized dashboard, a single exact host with all paths, the Shanghai calendar and an independently returned monthly total equal to 30 daily counts. Report missing or zero days separately.

### 首批记录

在 V40 发布后，从站主公开代码中找到七条线索，先保留全部请求尝试、四个主估值和三次拒估。三套模型都只使用页面结构，备案声明不参与预测。后续只读站主明确公开的月度汇总和对应日汇总。公开对照与无公开报表的站主盲测分开列示，不替换发布时保存的任何结果。

## Public candidate 08

[Forecasts](../data/studies/cold-lock-08.json) · [Activity](../data/studies/cold-activity-08.json) · [Publisher's display code](https://github.com/jiakezhu/jiakezhu.github.io/blob/de550306a11214dfad4f9d89b55ae55640f9b425/assets/story-visits.js#L4-L21)

The public display on jiakezhu.github.io advertises daily pageviews starting in November. No visible ICP filing. Locked from the homepage alone at 764 primary, 867 cadence and 929 activity, before retrieving the linked data. A running series from November onwards is admissible as a secondary comparison if it has all Shanghai dates for the exact host. It cannot enter the primary evaluation without an independent November total. Retain missing dates and zero dates as distinct outcomes.

第二组为中文 GitHub Pages 公开展示站，未见备案。查看站主公布的统计文件前已锁定三版估值。日序列若缺少独立月总数，只作辅助对照。

## Public candidates 09

[Three capture attempts for two hosts](../data/studies/cold-lock-09.json) · [Activity](../data/studies/cold-activity-09.json)

| Publisher documentation | Primary | Cadence | Activity | Scope to check |
| --- | ---: | ---: | ---: | --- |
| [hiohk.github.io](https://github.com/Hiohk/Hiohk.github.io/blob/06fc6d256085a73add56967d01e4894214fc20a6/README.md#L137-L149) | 488 | 373 | 407 | The footer offers a daily chart. Verify availability, dates, time basis and hostname. |
| [www.hustzhy.cn](https://github.com/HAOYI0727/ZHY-Blog/blob/a8c8be4b0e731d45f556fee82377190aa416901d/README.md#L183) | 1,266 | 1,515 | 2,514 | The publisher offers rolling windows only. Do not request or score them. A failed DNS attempt precedes a successful same-host HTTPS capture through the environment proxy. |

No visible homepage filing for either host. Every outcome in this section stays outside the owner trial.

第三组两个站的预测均已锁定。公开页面能选“全部”也要核实日期和汇总范围。滚动 30 天不等同于上一个自然月。

## Public candidates 10

[Inputs and primary estimates](../data/studies/cold-lock-10.json) · [Activity estimates](../data/studies/cold-activity-10.json)

| Website and discovery link | Primary | Cadence | Activity | Checks after publication |
| --- | ---: | ---: | ---: | --- |
| [puregxl.site](https://github.com/gaoxiaolei-s59/puregxl.site/blob/fff4fb481dd6a92bb78d207b56b32acaf77ac551/README.md#L7) | 295 | 317 | 321 | Homepage filing and self-hosted GoatCounter. Only use a public display. Check the host, dates, path coverage and timezone. |
| [www.xhhao.com](https://github.com/acanyo/plugin-data-statistics/blob/7b075bfdd6dfaf99be81145339a219cd3ee0f281/README.md#L96) | 1,492 | 1,892 | 1,589 | Homepage filing and two /chart links. Check whether the annual chart reports a November PV point and the daily chart reconciles. |
| [blog.timxs.com](https://github.com/acanyo/plugin-data-statistics/blob/7b075bfdd6dfaf99be81145339a219cd3ee0f281/README.md#L97) | 941 | 1,093 | 1,041 | A second demo link. No homepage filing in the capture. The first request failed with 522 before a successful HTTPS retry. Require a visible reporting link. |

These are public leads. Preserve a project total as a separate case if the host filter or day boundary is unknown. Exclude admin-only pages, visits and cumulative totals. Registration indicators describe publisher statements only.

两家网站首页可见备案声明。预测阶段只取访问规则、首页和站点地图，查看统计页前锁定数值。若月图和日图相符，但无法核实所在时区或主机筛选，单列为项目级对照。

## Public candidates 11

[Recorded forecasts](../data/studies/cold-lock-11.json) · [Activity](../data/studies/cold-activity-11.json)

| Discovery | Primary | Cadence | Activity | Evidence before inspecting the report |
| --- | ---: | ---: | ---: | --- |
| [blog.muyin.site](https://blog.muyin.site/sitemap.xml) | 664 | 644 | 647 | Homepage filing and a public /analysis path listed in a linked page sitemap. Verify chart type, coverage and monthly reconciliation. |
| [blog.iooioio.com](https://www.xhhao.com/links) | 1,939 | 2,594 | 2,139 | Homepage filing. The apparent public share points to a feed reader. Do not treat this as a traffic panel. |
| [amateur-debug.github.io](https://github.com/Amateur-debug/Amateur-debug.github.io/commit/c9e7353503948b111e835421da9e59224b2211d7) | 7,430 | 7,430 | 7,430 | No homepage filing. Installation evidence dated 17 November cannot establish a full November. Do not seek a partial month. |

新增两条首页带备案文字的线索和一个月中接入的对照站。站点地图只用于定位站主公开的报表页面，单凭网页路径或安装插件不能证明网站公布了月浏览量。
