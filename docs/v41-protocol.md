# V41 · What can a homepage tell us without a sitemap?

[中文](#中文) · [Original trial](v37-protocol.md) · [Earlier map comparison](v39.md) · [Homepage baseline](v40-homepage.md)

## Test before changing the default

An article count next to a link to the archive tells us how much material may sit behind the first page. A numbered last page can give a rougher clue. Neither measures traffic. We will test one rule on the known November 2026 panel. We looked at field availability before specifying it. The older outcomes have already been used for development, so this is retrospective.

1. Use only the HTML already available to the URL estimator. Accept one consistent, positive post count on a same-host archive or posts link. A number next to another label, a counter, a badge in a footer or a hidden element is insufficient. If there is no explicit total, require numbered same-host feed pages with both page two and a clear end indicated by a jump to a final number or by a last-page label. Require at least three visible article blocks. Approximate the last page as half full. Discard contradictory counts. Never visit an extracted link.
2. On a dated feed with no usable sitemap, fill **only the missing content size** in the V37 model with `log(1 + article count)`. Leave directory breadth missing. The existing fold-specific training range clips unsupported inputs. Do not change training labels, peer eligibility, the fit or the public primary estimate. Do not manufacture a sitemap. When the rule is unavailable, retain the original result, including any abstention.
3. Recompute the 45-site homepage-only comparison. Hide each target map while retaining maps from training peers. Exclude related domains, then repeat with each development collection source removed. Split off the six sites that already had no usable map, the nine transfer sites, visible filing markers and sites with fewer than 1,000 recorded PV. Separately test with maps available and check the nine extra historical controls. No score from one host is a second independent host.
4. Evaluate using whole PV. A hit requires `5 × max(estimate, actual) < 9 × min(estimate, actual)`. Include failures in the denominator and report error factors only for estimates. Keep the [existing conditions for a default change](v37-protocol.md#sequence). Never select the nicer answer for a site after checking its report.

For new sites, publish the attempt, digest, main estimate and comparison before reading counts. A public linked dashboard is a proxy. It cannot satisfy the private owner trial. Require the exact host, all paths, November 2026 in Asia/Shanghai, a separate total and reconciled daily PV. Keep absent dates, explicit zeros, related properties, unresolved scope, other languages and unverified filing text separate. Retain only minimal aggregate evidence.

## 中文

首页给出文章总数，或分页能够判断末页时，可以推测内容规模。先在 45 个旧站上隐藏目标地图，只补模型缺失的内容量，其他输入不变。文章数与浏览量分开保存。另看原本没有地图的 6 站、迁移组、备案线索组和 9 个补充对照。正好 1.8 倍算未中，拒估不移出分母。

新站在读实测前先提交预测和拒估记录。站主自愿分享的公开仪表盘单列，不能计入没有公开统计的小站盲测。沿用 2026 年 11 月北京时间、同一主机所有路径、独立月总数和逐日 PV 的原始口径。

## Public controls before reading results

### Batch 21

Two homepage links match public installations. [Discovery A](https://github.com/YUN-LOVE/astro-theme-pure/blob/1c8bc68272324c6ace543aaee09c28278ad34a50/src/pages/index.astro) and [discovery B](https://github.com/nondev10/my-blog/blob/15e6a34255f74ae09568030312d27f28e87a798a/src/config.ts) were checked against the live pages. No ICP text was identified on either homepage. The first page's language is also uncertain. Keep them outside the domestic cohort and out of training.

| Exact hostname | V37 primary | V38 | V40 | V41 | Acquisition |
| --- | ---: | ---: | ---: | --- | --- |
| blog.031312.xyz | 762 | 1,016 | 924 | Not applicable | Found an index and child after the first map returned 404 |
| blog.shihao.us.kg | 506 | 545 | 607 | No inventory | DNS failed on the map request. Keep the homepage-only estimate. |

[Captures](../data/studies/cold-lock-21.json) · [Activity](../data/studies/cold-activity-21.json) · [Inventory](../data/studies/cold-inventory-21.json)

两站只用作公开来源对照。第二站的地图请求解析失败，保留首次首页估值。新规则只在没有地图且能确定文章规模时才给出单独估值。
