"""Estimate a small site's pageviews without reading its traffic or rankings.

Only this local collector performs I/O. The scorer consumes aggregate page
structure and a fixed panel of unrelated sites. A missing map is not a zero.
"""

import re
from datetime import UTC, datetime
from hashlib import sha256
from http.client import HTTPException
from urllib.error import HTTPError

from lxml import etree, html

from . import cold_reference
from .public_information import allowed
from .sitemap_month import fetch_public, homepage, probe, structure
from .sitemap_scope import Scope
from .small_public import display
from .small_site import MIN_FEATURE_PEERS, MONTH, home_signals
from .small_snapshot import _filing, validate_site

ERRORS = (OSError, ValueError, HTTPException, etree.LxmlError)
VERSION = "v37"
# A few journal sites serve a tiny, literal navigation script instead of
# the homepage. Accept one destination with an optional language and ISSN.
# Do not evaluate JavaScript or follow a general redirect, even on this host.
_LANDING = re.compile(
    r"/(?:(?:cn|en|zh(?:-cn)?)/)?(?:\d{4}-\d{3}[\dx]/)?"
    r"(?:home|index)\.(?:s?html?|jsp)",
    re.I | re.ASCII,
)
_SPLASH = re.compile(
    r"""<script(?:\s+type=['"]text/javascript['"])?\s*>\s*"""
    r"(?://[^\r\n]*[\r\n]\s*)*"
    r"""window\.location\.href\s*=\s*(['"])([^'"\\\s]+)\1\s*;?\s*</script>""",
    re.I | re.ASCII,
)


def landing(host, raw):
    if len(raw) > 4096:
        return None
    match = _SPLASH.fullmatch(raw.decode("utf-8-sig", errors="replace").strip())
    if not match:
        return None
    origin = "https://" + host
    path = match[2].removeprefix(origin)
    return origin + path if _LANDING.fullmatch(path) else None


def canonical_mismatch(raw: bytes, host: str) -> bool:
    """Flag one explicit, different canonical homepage without following it.

    A canonical link is publisher metadata, not a redirect or proof of shared
    analytics. Never export the destination or use it to change the forecast.
    """
    if b"canonical" not in raw.lower():
        return False
    page = html.document_fromstring(raw, parser=html.HTMLParser(encoding="utf-8", no_network=True))
    targets = [
        link.get("href", "")
        for link in page.xpath("/html/head/link[@rel]")
        if "canonical" in link.get("rel").lower().split()
    ]
    if len(targets) != 1 or not targets[0].lower().startswith("https://"):
        return False
    try:
        return homepage(targets[0]) != host
    except ValueError:
        # Paths, query strings, credentials and malformed hosts are ambiguous.
        return False


def fetch_document(url):
    # Some sites return HTTP 200 with an empty body for an unspecified media
    # type. Ask for the documented format from the start, without retry loops.
    if url.endswith(".txt"):
        media = "text/plain,*/*;q=0.1"
    elif url.endswith(".xml"):
        media = "application/xml,text/xml;q=0.9,*/*;q=0.1"
    else:
        media = "text/html,application/xhtml+xml"
    return fetch_public(url, {"Accept": media, "Accept-Language": "zh-CN,zh;q=0.8,en;q=0.5"})


def collect(
    name,
    fetch=fetch_document,
    *,
    compare=False,
    scope=Scope.STANDARD,
    product_check=False,
    no_sitemap=False,
    inventory_check=False,
):
    """Read a robots file, homepage and optional same-host sitemap tree once."""
    host = homepage(name)
    root = f"https://{host}/"
    robots = root + "robots.txt"
    try:
        rules = fetch(robots)
    except HTTPError as error:
        if error.code != 404:
            raise
        rules = b""

    def permitted(url):
        if not url.startswith(root) or not allowed(host, url, lambda _: rules):
            raise ValueError("访问规则禁止此路径，或无法确认抓取许可")
        return fetch(url)

    raw = permitted(root)
    via = None
    entry = landing(host, raw)
    if entry:
        via = dict(url=entry, rootSha256=sha256(raw).hexdigest())
        raw = permitted(entry)
    home = home_signals(raw, host)
    sitemap = None
    if not no_sitemap:
        try:
            sitemap = probe(host, raw, permitted, scope=scope, robots=rules)
            structure(sitemap)
        except ERRORS:
            sitemap = None
    site = dict(
        url=root,
        capturedAt=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        icp=_filing(raw),
        home=home,
        map=sitemap,
    )
    validate_site(host, site, scope=scope)
    captured = dict(site=site, via=via)
    if compare:
        from .cold_cadence import evidence

        captured["context"] = evidence(raw, host)
        if canonical_mismatch(raw, host):
            captured["canonicalHostMismatch"] = True
    if inventory_check and sitemap is None:
        from . import cold_inventory

        captured["inventory"] = cold_inventory.evidence(raw, host)
    if product_check:
        # Use exactly the same HTML as the primary model. No script execution
        # or extra requests for analytics, downloads or linked pages.
        from . import cold_product

        purpose = cold_product.evidence(raw, home)
        captured["product"] = cold_product.forecast(host, home, sitemap, purpose)
    return captured


def forecast(host, site, *, exclude=(), scope=Scope.STANDARD):
    """The filing and capture time document the sample. Neither is a feature."""
    validate_site(host, site, scope=scope)
    home, snapshot = site["home"], site["map"]
    if not snapshot and not (home["links"] and (home["datedDays"] or home["archive"])):
        return None
    return display(host, home, snapshot, cold_reference.peers(host, exclude=exclude))


def receipt(
    name,
    fetch=fetch_document,
    *,
    compare=False,
    cms_maps=False,
    product_check=False,
    no_sitemap=False,
    inventory_check=False,
):
    if no_sitemap and cms_maps:
        raise ValueError("Choose either CMS discovery or no sitemap")
    host = homepage(name)
    scope = Scope.CMS if cms_maps else Scope.STANDARD
    capture = collect(
        host,
        fetch,
        compare=compare,
        scope=scope,
        product_check=product_check,
        no_sitemap=no_sitemap,
        inventory_check=inventory_check,
    )
    if no_sitemap:
        capture["sitemapSkipped"] = True
    site = capture["site"]
    prediction = forecast(host, site, scope=scope)
    if compare:
        from .cold_cadence import forecast as alternate

        capture["challenger"] = (
            alternate(host, site["home"], site["map"], capture["context"]) if prediction else None
        )
    return dict(
        method="structure-only",
        version="v39-cms" if cms_maps else VERSION,
        month=MONTH,
        host=host,
        **capture,
        prediction=prediction,
        reason="insufficient-structure" if prediction is None else None,
    )


def basis(prediction):
    """Describe the fitted point without changing previous locked forecasts."""
    if prediction is None:
        return "abstained"
    if prediction["sites"] < MIN_FEATURE_PEERS:
        return "peer-center"
    return "home-and-map" if prediction["pages"] is not None else "homepage"


def map_sensitivity(host, site, prediction, *, exclude=()):
    """Remove a map using the same peers and no further network access.

    A disagreement is a property of the model. It does not identify which
    estimate is closer, so the diagnostic never replaces a frozen point.
    """
    if site["map"] is None or prediction is None:
        return None
    reduced = forecast(host, {**site, "map": None}, exclude=exclude)
    if reduced is None:
        return {"homepageEstimate": None, "largeShift": None}
    points = (prediction["estimate"], reduced["estimate"])
    return {
        "homepageEstimate": reduced["estimate"],
        "largeShift": 5 * max(points) >= 9 * min(points),
    }


def lookup(
    name,
    fetch=fetch_document,
    *,
    cms_maps=False,
    product_check=False,
    activity_check=False,
    github_links=False,
    no_sitemap=False,
    inventory_check=False,
):
    record = receipt(
        name,
        fetch,
        compare=True,
        cms_maps=cms_maps,
        product_check=product_check,
        no_sitemap=no_sitemap,
        inventory_check=inventory_check,
    )
    result = record["prediction"]
    if result is None:
        raise ValueError("首页缺少足够的日期或导航信息，也没有可用的站点地图")
    result.update(
        model=record["method"],
        basis=basis(result),
        version=record["version"],
        capturedAt=record["site"]["capturedAt"],
        homeSha256=record["site"]["home"]["homeSha256"],
    )
    label = "2026 年 11 月小站 PV 试算，只用页面结构。可能严重高估低流量站，参考范围不保证覆盖。"
    if no_sitemap:
        result["sitemapSkipped"] = True
        label += "已按要求跳过站点地图。"
    if result["basis"] == "peer-center":
        label += (
            f"仅有 {result['sites']} 个同组参考站，估值取自同组稳健中心，样本不足以按本站结构细分。"
        )
    elif result["basis"] == "homepage" and not no_sitemap:
        label += "未取得可用站点地图，估值只依据首页。"
    if record.get("canonicalHostMismatch"):
        result["canonicalHostMismatch"] = True
        label += "首页的规范网址指向另一主机，访问量可能分散。请只核对输入主机的计数。"
    if result["group"] == "thin":
        result["warning"] = "limited-navigation"
        label += "首页导航和日期很少，下载或交互型网站可能被低估几个数量级。"
    sensitivity = map_sensitivity(record["host"], record["site"], result)
    if sensitivity is not None:
        result["mapSensitivity"] = sensitivity
        if sensitivity["largeShift"]:
            label += "移除地图后，两次估值相差至少 1.8 倍。这个差值不能判断哪一组更准。"
        elif sensitivity["homepageEstimate"] is None:
            label += "移除站点地图后，首页信息不足以单独估算。"
    # Never select the nearer of two predictions after seeing the answer.
    # Show an explicit experiment only when the point actually differs.
    other = record["challenger"]
    if other["estimate"] != result["estimate"]:
        result["experimental"] = dict(
            model="v38-cadence", **{key: other[key] for key in ("estimate", "low", "high")}
        )
        label += "另列更新日期与链接类型实验值，尚未证明优于原模型。"
    if record["via"] and re.search(r"/[0-9]{4}-[0-9]{3}[0-9xX]/", record["via"]["url"]):
        label += "该站使用期刊模板。同类机构的三份实测均超过区间上限。"
        result["warning"] = "journal-template"
    if evidence := record.get("inventory"):
        from . import cold_inventory

        check = cold_inventory.forecast(record["host"], record["site"]["home"], evidence)
        if check:
            result["inventoryCheck"] = check
            label += "另列首页文章数实验估值。文章数只能反映内容规模。"
    if activity_check:
        from . import cold_activity

        site = record["site"]
        activity = cold_activity.forecast(
            record["host"], site["home"], site["map"], record["context"]
        )
        result["activityCheck"] = dict(
            model=cold_activity.MODEL,
            **{key: activity[key] for key in ("estimate", "low", "high")},
        )
        label += "另列 V40 结构实验值，仅用相同页面，尚无独立验证。"
    if github_links:
        from . import cold_links

        links = cold_links.compare(record["host"], record["site"], record["context"])
        result["linkCheck"] = links
        if "inventoryCheck" in result and links["status"] == "estimated":
            from . import cold_combined

            # Both switches are explicit. Reuse the two points without
            # consulting the target or GitHub a second time.
            pair = cold_combined.point(result["inventoryCheck"]["estimate"], links["estimate"])
            result["combinedCheck"] = dict(model=cold_combined.MODEL, estimate=pair)
    if product := record.get("product"):
        result["productCheck"] = dict(model="v40-product", **product)
        label += "另列产品站实验估值。该方案由既往低估启发，尚无独立准确率证据。"
    elif product_check:
        label += "当前页面不符合产品站实验条件，未给出该项估值。"
    return label, result
