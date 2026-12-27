# V40 · Post-release validation

[Rules in force before V37](https://github.com/MounasCat/traffic-watch/blob/v40/docs/v37-protocol.md) · [Released code](https://github.com/MounasCat/traffic-watch/releases/tag/v40)

This branch records new observations separately. It does not change the shipped model, earlier benchmark scores or the 177 private-report invitations. The target remains November 2026. These opportunities were discovered in public source code for sites with apparent analytics links. Even a qualifying public count belongs in the public control group. Links in source do not establish a live share, tracker identity or a full month.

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

## 中文

在 V40 发布后，从站主公开代码中找到七条线索，先保留全部请求尝试、四个主估值和三次拒估。三套模型都只使用页面结构，备案声明不参与预测。后续只读站主明确公开的月度汇总和对应日汇总。公开对照与无公开报表的站主盲测分开列示，不替换发布时保存的任何结果。

## Public candidate 08

[Forecasts](../data/studies/cold-lock-08.json) · [Activity](../data/studies/cold-activity-08.json) · [Publisher's display code](https://github.com/jiakezhu/jiakezhu.github.io/blob/de550306a11214dfad4f9d89b55ae55640f9b425/assets/story-visits.js#L4-L21)

The public display on jiakezhu.github.io advertises daily pageviews starting in November. No visible ICP filing. Locked from the homepage alone at 764 primary, 867 cadence and 929 activity, before retrieving the linked data. A running series from November onwards is admissible as a secondary comparison if it has all Shanghai dates for the exact host. It cannot enter the primary evaluation without an independent November total. Retain missing dates and zero dates as distinct outcomes.

第二组为中文 GitHub Pages 公开展示站，未见备案。查看站主公布的统计文件前已锁定三版估值。日序列若缺少独立月总数，只作辅助对照。

## Public candidates 09

[All three pre-report primary attempts for two hosts](../data/studies/cold-lock-09.json) · [Activity](../data/studies/cold-activity-09.json)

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
