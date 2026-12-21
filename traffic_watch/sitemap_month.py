"""Local CLI for a small independent site. Never run the URL fetcher in the Worker."""

import argparse
import json
import re
from hashlib import sha256
from ipaddress import ip_address
from socket import getaddrinfo
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

import numpy as np
from lxml import etree

from .cn_campus import NoRedirect
from .signal_sources import PUBLIC, STUDIES, load


def parse_map(raw, host):
    if len(raw) > 4_000_000 or b"<!DOCTYPE" in raw or not raw.strip():
        raise ValueError("Unsupported sitemap")
    root = etree.fromstring(raw, parser=etree.XMLParser(resolve_entities=False, no_network=True))
    kind = etree.QName(root).localname
    if kind not in ("urlset", "sitemapindex") or root.getroottree().docinfo.doctype:
        raise ValueError("Expected a sitemap")
    index = kind == "sitemapindex"
    result = set()
    for item in root.findall("{*}sitemap" if index else "{*}url"):
        loc = item.findtext("{*}loc", "").strip()
        u = urlsplit(loc)
        if u.netloc != host or u.scheme != "https" or u.fragment or u.query:
            raise ValueError("Unexpected sitemap origin or URL scope")
        if index and not re.fullmatch(r"/(?:[a-zA-Z0-9_-]+/)*sitemap[a-zA-Z0-9_-]*\.xml", u.path):
            raise ValueError("Unsupported child sitemap")
        result.add(loc)
    if not result or (index and len(result) > 4):
        raise ValueError("Empty or large sitemap")
    return index, result


def read_maps(host, entry, fetch):
    docs = []

    def read(url):
        raw = fetch(url)
        index, links = parse_map(raw, host)
        docs.append(dict(url=url, sha256=sha256(raw).hexdigest()))
        return index, links

    index, links = read(entry)
    if index:
        pages = set()
        for url in sorted(links):
            nested, urls = read(url)
            if nested:
                raise ValueError("Nested index")
            pages.update(urls)
    else:
        pages = links
    return dict(pages=len(pages), documents=docs)


def homepage(text):
    u = urlsplit(text if "://" in text else "https://" + text)
    if (
        u.scheme != "https"
        or u.netloc.lower() != u.hostname
        or u.path not in ("", "/")
        or u.query
        or u.fragment
        or not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,}", u.hostname)
        or u.hostname.endswith((".internal", ".localhost", ".local", ".onion", ".home.arpa"))
    ):
        raise ValueError("请输入公开网站的 HTTPS 首页")
    return u.hostname


def probe(host):
    if not all(ip_address(item[4][0]).is_global for item in getaddrinfo(host, 443)):
        raise ValueError("Public websites only")
    client = build_opener(NoRedirect())

    def fetch(url):
        req = Request(url, headers={"User-Agent": "TrafficWatch/1.0 (public sitemap metadata)"})
        with client.open(req, timeout=12) as response:
            return response.read(4_000_001)

    for name in ("sitemap.xml", "sitemap-index.xml"):
        try:
            return read_maps(host, f"https://{host}/{name}", fetch)
        except HTTPError as error:
            if error.code != 404:
                raise
    raise ValueError("没有匹配的公开站点地图")


def fit(rows, pages):
    if len(rows) < 5 or pages <= 0:
        raise ValueError("Not enough comparable sites")
    x, y = np.log(rows).T
    z = x - x.mean()
    slope = np.clip((z @ (y - y.mean())) / (z @ z + 3), 0, 1)
    return float(np.exp(np.median(y - slope * x) + slope * np.log(pages)))


def training(sites, ranked):
    return {
        name: (s["map"]["pages"], s["months"]["2026-11"]["pageviews"])
        for name, s in sites.items()
        if name not in ranked and "map" in s and "2026-11" in s["months"]
    }


def forecast(pool, host, pages):
    # A www alias cannot reintroduce the target as a training observation.
    rows = [v for h, v in pool.items() if h.removeprefix("www.") != host.removeprefix("www.")]
    counts = [x for x, _ in rows]
    if not counts or not min(counts) <= pages <= max(counts):
        raise ValueError("站点规模超出参考样本范围")
    lower, upper = [], []
    for i, (size, pv) in enumerate(rows):
        rest = rows[:i] + rows[i + 1 :]
        factor = np.exp(abs(np.log(fit(rest, size) / pv)))
        point = fit(rest, pages)
        lower.append(point / factor)
        upper.append(point * factor)
    return dict(
        pages=pages,
        sites=len(rows),
        estimate=round(fit(rows, pages)),
        low=int(min(lower)),
        high=int(np.ceil(max(upper))),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    args = parser.parse_args()
    try:
        name = homepage(args.url)
        sites = load(STUDIES / "cn-months.json")["sites"]
        sparse = load(PUBLIC / "sparse-month.json")["hosts"]
        known = next((s for s in sites.values() if name in s["source"]), None)
        if known:
            result = {m: r["pageviews"] for m, r in known["months"].items()}
            print("公开计数器月 PV", json.dumps(result))
        else:
            if (
                name in sparse
                or name.removeprefix("www.") in load(PUBLIC / "reach-index.json")["rows"]
            ):
                raise ValueError("域名已有排名或链接图记录，请使用网页的域名估算")
            snapshot = probe(name)
            print("仅适用于小型独立内容站，以 2026 年 11 月的公开月 PV 为参照。范围为探索性估计。")
            print(json.dumps(forecast(training(sites, sparse), name, snapshot["pages"])))
    except (OSError, ValueError, etree.XMLSyntaxError) as error:
        parser.error(str(error))
