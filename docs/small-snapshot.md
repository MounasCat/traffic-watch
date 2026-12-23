# 中文独立站首页与站点地图快照

这些公开页面特征让看板能处理一批缺少排名信号的中文网站。快照不包含目标站点的访问量，不能用来证明预测误差。统计口径为精确主机，站点的子域名可能分别提供不同内容。

## 来源和范围

- [Tim Qian 中文独立博客目录](https://github.com/timqian/chinese-independent-blogs/blob/796724b63866ad30843c123e8c710254041f5588/README.md)和[独立维护的同许可分支](https://github.com/lovexw/chinese-independent-blogs/blob/f813a695de7ca40018f6673cb520c01ddad48db7/README.md)只用于发现域名。目录采用 [MIT 许可](CHINESE-INDEPENDENT-BLOGS-LICENSE.txt)。已收录在旧版站点地图示例中的域名不重复计入。
- 仅采集允许访问的公开 HTTPS 首页及同主机站点地图。没有跟随首页里的文章、外部网站、用户资料或统计面板链接。缺失地图保留为空。
- 优先保留有归档或至少两个不同发布日期的中文内容站。人工复核异域来源声明、加载占位页、导航目录和混合用途首页。中文站点可能由境外作者运营。可见的 ICP 号仅为网页自述，未逐一核对工信部登记。
- 页面在 2026 年 12 月采集。统计日期截至 11 月 30 日，仅排除之后的日期，首页链接和地图仍反映实际采集时的状态。这些数据适用于回看，不可作为 11 月底前已获取的预测信号。
- 随包仅提供聚合特征、来源 URL、抓取时间与 SHA-256。原始网页和站点地图由各站点维护，使用时应复核相关条款。

## 离线核验

在仓库根目录运行以下命令。将 SNAPSHOT 替换为快照 JSON 的路径。审核未筛选候选时可另加 --include-undated。

    python -m traffic_watch.small_snapshot SNAPSHOT
    python -m traffic_watch.small_snapshot SNAPSHOT --cache ORIGINALS

第一条核对字段、引用、时间、同主机范围和重复记录。第二条还读取 ORIGINALS 目录中以 SHA-256 命名的原始字节，重算首页与站点地图特征。后续再访问网站可能得到已修改的内容，无法恢复原始快照。

提取一个站点时，按入口地图、子地图的顺序传入 URL 到 XML 字节的映射。没有地图时传入空字典。

    from pathlib import Path
    from traffic_watch.small_snapshot import extract_site, validate_site

    site = extract_site(
        "blog.example.org",
        Path("home.html").read_bytes(),
        {"https://blog.example.org/sitemap.xml": Path("sitemap.xml").read_bytes()},
        "2026-12-23T10:20:00Z",
    )
    validate_site("blog.example.org", site)

调用 validate_snapshot 时可通过 excluded 参数传入历史观测及排名覆盖主机。脚本会同时排除对应的 www 别名。
