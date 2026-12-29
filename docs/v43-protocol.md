# V43 · When a group estimate gives different sites the same number

[中文](#中文) · [Earlier product study](v40-portal.md) · [V42 field checks](v42.md#additional-field-checks) · [Default-change criteria](v37-protocol.md#sequence)

Two new hosts with different sitemaps received the same 7,430 PV estimate. The reason is a group of only five reference sites. The historical answers are already known. Test one partial-pooling rule without changing the V37 primary. Keep the test out of training and separate from the new publisher archive.

## Fixed comparison

1. Use the original homepage, sitemap and V37 peer set. Require a sparse homepage, a real usable sitemap, at least four but fewer than eight sparse peers, at least three of them with maps, and at least eight dated peers with maps. Do not fill a missing map. Do not replace a refusal. Do not read a tracker, title, live count or outside data to choose the result.
2. Learn one common structural slope vector from all mapped peers. Fit separate, unpenalized intercepts for sparse and dated peers. Use the original four coordinates for log content size, adjusted directory breadth, internal navigation and external hosts. Omit recency for both groups. Center inputs on training medians. Use the existing Huber transition at log(1.8), slope penalty 2 and 48 updates. Bound each target coordinate to the observed sparse range. Constrain the adjustment to within a factor of 1.8 of the unrounded sparse group center. Round to a whole PV once. Keep the original point when inapplicable.
3. Compare identical opportunities over all 45 historical sites and the six sparse cases. Exclude the target family, then remove peers from its entire collection source. The nine transfer sites never enter training. Show refusals, factors among estimates, strict hits below 1.8×, misses of at least 5× and the number changed. Repeat on the nine separate controls. Do not select a better result after reading a label.
4. Recompute eligible owner invitations without requesting traffic. Include the two motivating hosts separately as illustrations only. Keep public GA4 aggregates, dashboards with unknown calendar boundaries and private trial outcomes separate.

## 中文

两个站都被估成 7,430 PV，原因是同组只有 5 个参考站。预先指定一个替代方案，让两组共享内容量、目录、内外链接的变化系数，分别估计起点。只对有完整地图、参考站过少的稀疏首页做对照。输入限于稀疏参考站范围，修正幅度不超过原组中心的 1.8 倍。该上限约束的是两个估值之间的差距，不限制真实误差。

不改变主估值、拒估和训练数据。只用既有站点回算，另列有无迁移和整来源留出的差异。由同一批已知答案产生的改进，不足以证明对陌生小站有效。
