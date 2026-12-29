# V42 · Do archive size and public citations complement each other?

[中文](#中文) · [V40 public links](v40-homepage.md) · [V41 post count](v41.md) · [Default-change criteria](v37-protocol.md#sequence)

## One fixed decision

An active blog with a large archive can have few readers. A popular repository can refer to a small blog. The two signals describe different things. Test one combination, without fitting a new weight. The historical answers and the individual models' results are already known.

- Start with the primary structure estimate. Keep real maps, refusals and sites with too few training peers unchanged. Apply this test only to a dated, non-sparse homepage with no usable map.
- When both estimates exist, take the nearest integer to the geometric mean of the V41 article-count estimate and the V40 link estimate. This gives both equal weight on the log scale used to compare error factors. Use only the first 100 public file matches in the existing link snapshot. Count zero as a valid search result. A failed search is missing.
- Preserve the available comparison if only one exists. Preserve the homepage-only result if neither exists. Never send the host to GitHub unless the caller explicitly opts into `--github-links`. Never retry after consulting an answer.
- Evaluate the paired change from **public links alone**, also showing the original and archive versions. Hide the target's map, then restore maps as collected. Keep all 45 opportunities in the denominator, including refusals. Use the original 36 development peers, omit the target family and repeat withholding its whole collection source. Report the six originally unmapped hosts, nine later sites, nine sites with filing text and sites below 1,000 measured PV. Separately inspect the nine controls with new counts collected using the same public query. Keep a separate count of rows where both signals contribute.
- A hit is strictly below 1.8×. Report median and 90th percentile factors among estimates and counts of at least 5×. Recheck the prior 112 homepage-only invitations without accessing owner measurements. These invitation comparisons must not affect scoring or model selection.

This work measures retrospective error. No combination of the historical rows can by itself change the public default or establish an accuracy guarantee.

## 中文

把文章规模和公开引用的实验估值按几何平均合成，只试一个固定权重。有一个缺失就保留另一个。两者都缺失则沿用主估值，原先拒估的仍拒估。与只用引用时比较，同时列出原始首页和文章数对照。分别报告隐藏地图、真实缺地图、整来源留出、迁移组、备案文字组、小流量组和另外九个对照。只统计严格低于 1.8 倍的命中，拒估保留在分母。112 个待核验的站点没有答案，不参加调参或计分。
