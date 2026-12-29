"""Estimate a public URL locally. The default requires no credentials."""

import argparse
import json
from pathlib import Path

from . import cold_start
from .sitemap_month import homepage

VERSION = "42.0.0"


def estimate(
    url,
    *,
    cms_maps=False,
    product_check=False,
    activity_check=False,
    github_links=False,
    no_sitemap=False,
    inventory_check=False,
    fetch=cold_start.fetch_document,
):
    """Emit model evidence only. Exclude markup and private counts."""
    host = homepage(url)
    _, point = cold_start.lookup(
        host,
        fetch,
        cms_maps=cms_maps,
        product_check=product_check,
        activity_check=activity_check,
        github_links=github_links,
        no_sitemap=no_sitemap,
        inventory_check=inventory_check,
    )
    return {"host": host, "client": VERSION, **point}


def describe(point, en):
    def t(english, chinese):
        return english if en else chinese

    yield f"{point['host']}   {point['month']}   {point['estimate']:,} PV"
    yield t("Reference range", "参考范围") + f"   {point['low']:,} – {point['high']:,} PV"
    yield t(
        "The primary uses page structure alone. Its reference range can miss badly.",
        "主估值仅按网页结构估算，未读取流量报表或排名。实际流量可能远在范围之外。",
    )
    if point.get("sitemapSkipped"):
        yield t("Sitemaps skipped by request.", "已按要求跳过站点地图。")
    if point["basis"] == "peer-center":
        yield t(
            f"Only {point['sites']} comparable sites. The point is a shared group estimate.",
            f"仅有 {point['sites']} 个同类样本，展示同组稳健中心。",
        )
    elif point["pages"] is None:
        if not point.get("sitemapSkipped"):
            yield t("Homepage only. No usable sitemap.", "没有可用的站点地图，仅使用首页。")
    else:
        yield t("Sitemap URLs", "地图收录网址") + f"   {point['pages']:,}"
    if point.get("canonicalHostMismatch"):
        yield t(
            "The canonical homepage uses another host. Traffic may be split. "
            "Compare only counts for the host you entered.",
            "首页的规范网址指向另一主机，访问量可能分散。请只核对输入主机的计数。",
        )
    if point.get("warning") == "journal-template":
        yield t(
            "Journal template. All three previously checked sites exceeded the upper endpoint.",
            "期刊模板。同类机构三站实测均超出参考范围上限。",
        )
    if point["group"] == "thin":
        yield t(
            "Sparse HTML. A download site may be underestimated by orders of magnitude.",
            "首页日期和链接很少，下载或交互型网站可能被低估几个数量级。",
        )
    if point.get("caution") == "extrapolation":
        yield t("Some signals fall outside the peer range.", "部分信号超出参考站范围。")
    test = point.get("mapSensitivity")
    if test:
        if test["homepageEstimate"] is None:
            yield t("No estimate without the sitemap.", "仅靠首页无法估算。")
        else:
            yield t("Without the sitemap", "移除地图后") + f"   {test['homepageEstimate']:,} PV"
        if test["largeShift"]:
            yield t(
                "The two estimates differ by at least 1.8×. Their accuracy is unknown.",
                "有无地图的估值相差至少 1.8 倍，无法据此判断哪组更准。",
            )
    if "experimental" in point:
        label = t("Experimental comparison", "实验对照")
        yield label + f"   {point['experimental']['estimate']:,} PV"
    if check := point.get("linkCheck"):
        if check["status"] == "estimated":
            label = t("Public link experiment", "公开引用实验估值")
            yield label + f"   {check['estimate']:,} PV"
            yield t(
                f"{check['owners']} citing owners in {check['files']} GitHub files. "
                "Links do not measure clicks. No independent validation.",
                f"GitHub 检索返回 {check['files']} 个文件，筛选后剩 {check['owners']} 个引用账号。"
                "引用不代表点击，实验未经独立验证。",
            )
        elif check["status"] == "unavailable":
            yield t(
                "GitHub search unavailable. Check gh sign-in or quota. Primary unchanged.",
                "GitHub 检索不可用，请检查 gh 登录和查询额度。主估值不变。",
            )
        else:
            yield t(
                "Link experiment only applies to supported homepages without a usable sitemap.",
                "仅在没有可用地图且首页特征足够时尝试引用实验。",
            )
    if inventory := point.get("inventoryCheck"):
        count = inventory["articles"]
        if inventory["method"] == "archive":
            yield t(f"Archive link lists {count:,} posts.", f"归档链接标出 {count:,} 篇文章。")
        else:
            yield t(
                f"Pagination suggests about {count:,} posts.",
                f"根据分页推算约有 {count:,} 篇文章。",
            )
        yield (
            t("V41 inventory estimate", "V41 内容规模实验估值") + f"   {inventory['estimate']:,} PV"
        )
        yield t(
            "Post counts do not measure traffic. Use the primary for scoring.",
            "文章数不能衡量浏览量，核对时仍以主估值为准。",
        )
    if combined := point.get("combinedCheck"):
        label = t("V42 posts and links", "V42 文章数与引用组合实验")
        yield label + f"   {combined['estimate']:,} PV"
        yield t(
            "The combination did not improve the overall hit rate on historical sites.",
            "与只用公开引用相比，组合未提高旧站总体命中率。",
        )
    if activity := point.get("activityCheck"):
        label = t("V40 research comparison", "V40 结构实验估值")
        yield label + f"   {activity['estimate']:,} PV"
        yield t(
            "Chosen on historical sites. Independent accuracy is unknown.",
            "在已知样本上选出。未经过独立验证，核对时仍以原估值为准。",
        )
    if product := point.get("productCheck"):
        label = t("Experimental product estimate", "产品站实验估值")
        yield label + f"   {product['estimate']:,} PV"
        yield t(
            f"Only {product['sparseMaps']} sparse sites. No independent accuracy evidence.",
            f"针对已知低估提出的实验，稀疏站样本仅 {product['sparseMaps']} 个。未经独立验证。",
        )
        if product["capped"]:
            yield t("Sitemap capped at training limit.", "地图超出训练范围，按边界计算。")


def main(argv=None):
    parser = argparse.ArgumentParser(
        # Sending a hostname to GitHub requires the full --github-links opt-in.
        allow_abbrev=False,
        description="Estimate November 2026 pageviews from public HTTPS page structure.",
    )
    parser.add_argument("url", help="Public hostname or HTTPS homepage")
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--en", action="store_true", help="English output")
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    maps = parser.add_mutually_exclusive_group()
    maps.add_argument("--no-sitemap", action="store_true", help="Skip all sitemap requests")
    parser.add_argument(
        "--inventory-check",
        action="store_true",
        help="Compare a V41 post count proxy when there is no usable map. No extra requests.",
    )
    maps.add_argument("--cms-maps", action="store_true", help="Allow bounded same-host CMS indexes")
    parser.add_argument(
        "--product-check",
        action="store_true",
        help="Try an unvalidated product-site estimate on the same documents",
    )
    parser.add_argument(
        "--activity-check",
        action="store_true",
        help="Compare the V40 activity model on the same documents",
    )
    parser.add_argument(
        "--github-links",
        action="store_true",
        help="When no sitemap is usable, send only the host to GitHub code search via gh",
    )
    parser.add_argument(
        "--save-json",
        type=Path,
        metavar="FILE",
        help="Create a new local JSON file for the browser checker without overwriting a file",
    )
    options = parser.parse_args(argv)
    try:
        point = estimate(
            options.url,
            cms_maps=options.cms_maps,
            product_check=options.product_check,
            activity_check=options.activity_check,
            github_links=options.github_links,
            no_sitemap=options.no_sitemap,
            inventory_check=options.inventory_check,
        )
    except cold_start.ERRORS as exc:
        # Do not echo credentials, pasted URLs or private response bodies.
        if options.en:
            parser.error("No estimate. Check the HTTPS homepage and its access rules.")
        parser.error(f"未能估算，请核对 HTTPS 首页、访问许可和页面结构（{type(exc).__name__}）。")
    if options.save_json:
        # Browser imports use UTF-8 on every OS, including Windows terminals
        # where shell redirection may use a different default encoding.
        try:
            with options.save_json.open("x", encoding="utf-8") as output:
                json.dump(point, output, ensure_ascii=False, allow_nan=False)
                output.write("\n")
        except OSError:
            if options.en:
                parser.error("Cannot create the JSON file. Choose a new writable path.")
            parser.error("无法创建 JSON 文件。请选用可写入的新文件名。")
    if options.json:
        print(json.dumps(point, ensure_ascii=False, allow_nan=False))
    else:
        print("\n".join(describe(point, options.en)))
        if options.inventory_check and "inventoryCheck" not in point:
            if point["pages"] is not None:
                print(
                    "A map is available. Inventory comparison skipped."
                    if options.en
                    else "已有站点地图，跳过文章数实验。"
                )
            else:
                print(
                    "No reliable archive total or last page."
                    if options.en
                    else "没有可用于本次估算的归档或末页信息。"
                )
        if options.product_check and "productCheck" not in point:
            print("Product check not applicable." if options.en else "不适用产品站实验。")


if __name__ == "__main__":
    main()
