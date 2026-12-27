"""Estimate a small site's pageviews without reading its traffic or rankings.

Only this local collector performs I/O. The scorer consumes aggregate page
structure and a fixed panel of unrelated sites. A missing map is not a zero.
"""

import re
from datetime import UTC, datetime
from hashlib import sha256
from http.client import HTTPException
from urllib.error import HTTPError

from lxml import etree

from . import cold_reference
from .public_information import allowed
from .sitemap_month import fetch_public, homepage, probe, structure
from .small_public import display
from .small_site import MONTH, home_signals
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


def collect(name, fetch=fetch_document, *, compare=False):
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
    try:
        sitemap = probe(host, raw, permitted)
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
    validate_site(host, site)
    captured = dict(site=site, via=via)
    if compare:
        from .cold_cadence import evidence

        captured["context"] = evidence(raw, host)
    return captured


def forecast(host, site, *, exclude=()):
    """The filing and capture time document the sample. Neither is a feature."""
    validate_site(host, site)
    home, snapshot = site["home"], site["map"]
    if not snapshot and not (home["links"] and (home["datedDays"] or home["archive"])):
        return None
    return display(host, home, snapshot, cold_reference.peers(host, exclude=exclude))


def receipt(name, fetch=fetch_document, *, compare=False):
    host = homepage(name)
    capture = collect(host, fetch, compare=compare)
    site = capture["site"]
    prediction = forecast(host, site)
    if compare:
        from .cold_cadence import forecast as alternate

        capture["challenger"] = (
            alternate(host, site["home"], site["map"], capture["context"]) if prediction else None
        )
    return dict(
        method="structure-only",
        version=VERSION,
        month=MONTH,
        host=host,
        **capture,
        prediction=prediction,
        reason="insufficient-structure" if prediction is None else None,
    )


def lookup(name, fetch=fetch_document):
    record = receipt(name, fetch, compare=True)
    result = record["prediction"]
    if result is None:
        raise ValueError("首页缺少足够的日期或导航信息，也没有可用的站点地图")
    result.update(
        model=record["method"],
        version=record["version"],
        capturedAt=record["site"]["capturedAt"],
        homeSha256=record["site"]["home"]["homeSha256"],
    )
    label = "2026 年 11 月小站 PV 试算，只用页面结构。可能严重高估低流量站，参考范围不保证覆盖。"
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
    return label, result
