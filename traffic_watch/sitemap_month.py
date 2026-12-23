"""Local CLI for a small independent site. Never run the URL fetcher in the Worker."""

import argparse
import json
import re
from hashlib import sha256
from ipaddress import ip_address
from socket import getaddrinfo
from urllib.error import HTTPError
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import Request, build_opener

import numpy as np
from lxml import etree, html

from .cn_campus import NoRedirect
from .signal_sources import PUBLIC, STUDIES, load


def parse_map(raw, host, alternates=None):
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
        if not index and alternates is not None:
            for link in item.findall("{http://www.w3.org/1999/xhtml}link"):
                language = link.get("hreflang", "").strip().lower()
                href = link.get("href", "").strip()
                if (
                    link.get("rel") == "alternate"
                    and re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*", language)
                    and href.startswith(f"https://{host}/")
                ):
                    alternates.setdefault(loc, set()).add((href, language))
    if not result or (index and len(result) > 4):
        raise ValueError("Empty or large sitemap")
    return index, result


def topic_pages(pages, alternates):
    """Only collapse complete, reciprocal same-host groups. Never follow an alternate."""
    groups = {}
    languages = {}
    for page, links in alternates.items():
        peers = {page}
        for href, language in links:
            if href in pages:
                peers.add(href)
                languages.setdefault(href, set()).add(language)
        if len(peers) > 1:
            groups.setdefault(frozenset(peers), set()).add(page)

    def key(url):
        path = urlsplit(url).path
        return path.count("/"), len(path), url

    result = pages.copy()
    for peers, members in groups.items():
        # Every member must declare the same set of siblings. Reject ambiguous labels.
        if members != peers or any(len(languages[u]) != 1 for u in members):
            continue
        if len({next(iter(languages[u])) for u in members}) != len(members):
            continue
        result.difference_update(members)
        result.add(min(members, key=key))
    return result


def read_maps(host, entry, fetch, *, initial=None):
    docs = []
    alternates = {}

    def read(url):
        raw = initial if url == entry and initial is not None else fetch(url)
        index, links = parse_map(raw, host, alternates)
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
    content, directories = content_counts(pages)
    counts = dict(pages=len(pages), content=content, directories=directories, documents=docs)
    if alternates:
        distinct = topic_pages(pages, alternates)
        if len(distinct) < len(pages):
            topics, parents = content_counts(distinct)
            if 0 < topics < content:
                counts.update(topics=topics, parents=parents)
    return counts


def content_counts(pages):
    # Ignore listing pages when counting content and its parent directories.
    listings = {"tags", "tag", "categories", "category", "page"}

    def is_content(p):
        if p[0].lower() in {"archive", "archives"}:
            # A blog can publish posts as /archives/title or /archives/123.
            return len(p) > 1 and p[1].lower() not in listings
        return p[0].lower() not in listings and not (
            len(p) == 1 and len(p[0]) <= 3 and p[0].isdigit()
        )

    paths = [unquote(urlsplit(page).path).strip("/").split("/") for page in pages]
    content = [p for p in paths if is_content(p)]
    parents = {tuple(p[:-1]) for p in content if len(p) > 1}
    return len(content), len(parents)


def home_links(raw, host):
    if not raw.strip() or len(raw) > 4_000_000:
        raise ValueError("Unsupported homepage")
    # Do not follow any of these links. Collapse anchors, queries and repeated navigation.
    tree = html.fromstring(raw, parser=html.HTMLParser(no_network=True))
    paths = set()
    for link in tree.xpath("//a/@href"):
        try:
            target = urlsplit(urljoin("https://" + host + "/", link.strip()))
        except ValueError:
            continue
        if (
            target.scheme in ("http", "https")
            and target.netloc.lower() == host
            and target.path not in ("", "/")
        ):
            paths.add(target.path)
    return dict(links=len(paths), homeSha256=sha256(raw).hexdigest())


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


def fetch_public(url, headers=None):
    host = homepage("https://" + urlsplit(url).netloc)
    if urlsplit(url).scheme != "https" or not all(
        ip_address(item[4][0]).is_global for item in getaddrinfo(host, 443)
    ):
        raise ValueError("Public HTTPS websites only")
    client = build_opener(NoRedirect())
    req = Request(
        url, headers={"User-Agent": "TrafficWatch/1.0 (public website metadata)", **(headers or {})}
    )
    with client.open(req, timeout=12) as response:
        raw = response.read(4_000_001)
        if len(raw) > 4_000_000:
            raise ValueError("Public document too large")
        return raw


def probe(host, raw=None, fetch=fetch_public):
    for name in ("sitemap.xml", "sitemap-index.xml"):
        try:
            entry = f"https://{host}/{name}"
            raw_map = fetch(entry)
            # Some static hosts serve the HTML app (HTTP 200) for unknown
            # paths. Only try the second same-origin name in this case or on
            # HTTP 404. A malformed XML map must still fail closed.
            if re.match(rb"\s*(?:<!doctype\s+html\b|<html\b)", raw_map, re.I):
                continue
        except HTTPError as error:
            if error.code != 404:
                raise
        else:
            return {
                **read_maps(host, entry, fetch, initial=raw_map),
                **home_links(raw if raw is not None else fetch(f"https://{host}/"), host),
            }
    raise ValueError("没有匹配的公开站点地图")


def fit(rows, pages):
    if len(rows) < 5 or pages <= 0:
        raise ValueError("Not enough comparable sites")
    x, y = np.log(rows).T
    z = x - x.mean()
    slope = np.clip((z @ (y - y.mean())) / (z @ z + 3), 0, 1)
    return float(np.exp(np.median(y - slope * x) + slope * np.log(pages)))


def structure(snapshot):
    fields = ("content", "directories", "links")
    if (
        any(type(snapshot[k]) is not int or snapshot[k] < 0 for k in (*fields, "pages"))
        or not (
            0 < snapshot["content"] <= snapshot["pages"]
            and snapshot["directories"] <= snapshot["content"]
        )
        or not re.fullmatch(r"[0-9a-f]{64}", snapshot["homeSha256"])
    ):
        raise ValueError("Invalid content counts or homepage digest")
    if "topics" in snapshot or "parents" in snapshot:
        if not (
            type(snapshot.get("topics")) is int
            and type(snapshot.get("parents")) is int
            and 0 < snapshot["topics"] < snapshot["content"]
            and 0 <= snapshot["parents"] <= min(snapshot["topics"], snapshot["directories"])
        ):
            raise ValueError("Invalid alternate counts")
    return [snapshot[k] for k in fields]


def without_alternates(snapshot):
    return {k: v for k, v in snapshot.items() if k not in ("topics", "parents")}


def fit_structure(rows, target):
    """Regularize the log counts. No domain identity or PV from target in the design."""
    if len(rows) < 5:
        raise ValueError("Not enough comparable sites")
    x = np.log1p([structure(d) for d, _ in rows])
    y = np.log([pv for _, pv in rows])
    z = x - x.mean(axis=0)
    slopes = np.linalg.solve(z.T @ z + np.eye(x.shape[1]), z.T @ (y - y.mean()))

    def predict(features):
        delta = np.clip(np.log1p(features), x.min(axis=0), x.max(axis=0)) - x.mean(axis=0)
        return y.mean() + delta @ np.clip(slopes, 0, 1)

    # Fit only on observed page counts. At inference, translations may reach new readers
    # or share demand. Average those two scenarios on the fitted log scale.
    point = predict(structure(target))
    if "topics" in target:
        distinct = predict([target["topics"], target["parents"], target["links"]])
        point = (point + distinct) / 2
    return float(np.exp(point))


def training(sites, ranked, *, structured=False):
    return {
        name: (s["map"] if structured else s["map"]["pages"], s["months"]["2026-11"]["pageviews"])
        for name, s in sites.items()
        if name not in ranked and "map" in s and "2026-11" in s["months"]
    }


def forecast(pool, host, target):
    structured = isinstance(target, dict)
    predict = fit_structure if structured else fit
    pages = target["pages"] if structured else target
    # A www alias cannot reintroduce the target as a training observation.
    rows = [v for h, v in pool.items() if h.removeprefix("www.") != host.removeprefix("www.")]
    counts = [x["pages"] if structured else x for x, _ in rows]
    if not counts or not min(counts) <= pages <= max(counts):
        raise ValueError("站点规模超出参考样本范围")
    lower, upper = [], []
    for i, (size, pv) in enumerate(rows):
        rest = rows[:i] + rows[i + 1 :]
        factor = np.exp(abs(np.log(predict(rest, size) / pv)))
        point = predict(rest, target)
        lower.append(point / factor)
        upper.append(point * factor)
    result = dict(
        pages=pages,
        sites=len(rows),
        estimate=round(predict(rows, target)),
        low=int(min(lower)),
        high=int(np.ceil(max(upper))),
    )
    if structured and "topics" in target:
        result.update(
            topics=target["topics"],
            parents=target["parents"],
            unadjusted=round(predict(rows, without_alternates(target))),
        )
    return result


def lookup(name, fetch=fetch_public):
    from .public_month import measure

    name = homepage(name)

    sites = load(STUDIES / "cn-months.json")["sites"]
    # Keep the new measurements out of the frozen training pool.
    external = load(STUDIES / "cn-external.json")["sites"]
    extra = load(STUDIES / "cn-extra-months.json")["sites"]
    verified = load(STUDIES / "cn-verified.json")["sites"]
    known = [
        site
        for cohort in (sites, external, extra, verified)
        for site in cohort.values()
        if name in site["source"]
    ]
    if known:
        first = known[0]
        result = {}
        for site in known:
            # A supplement may extend the same counter, never overwrite an earlier month.
            if (
                site["tracker"] != first["tracker"]
                or site["share"] != first["share"]
                or set(site["source"]) != set(first["source"])
                or result.keys() & site["months"].keys()
            ):
                raise ValueError("同一主机的计数器范围不一致或月份重复")
            result.update({m: r["pageviews"] for m, r in site["months"].items()})
        for row in load(PUBLIC / "cn-history.json")["rows"]:
            if row["host"] != name:
                continue
            if (
                row["hosts"] != [name]
                or list(first["source"]) != [name]
                or row["url"] != first["share"]
                or row["period"] in result
            ):
                raise ValueError("补录月份的主机或来源不一致，或月份重复")
            result[row["period"]] = row["monthlyPv"]
        label = "公开计数器月 PV"
        if name in extra:
            from .cn_extra_months import PROFILES

            _, _, scope, note = PROFILES[name]
            label += f" · {scope}。{note}"
        record = dict(
            hosts=list(first["source"]), source=first["share"], months=dict(sorted(result.items()))
        )
        prior = load(PUBLIC / "prior-month.json").get(name)
        if prior:
            if "2026-11" in result or prior["priorPv"] != result.get("2026-10"):
                raise ValueError("上月来源或月份冲突")
            # Never insert the projection in the observed month series.
            record["projection"] = prior
            label += "。另列 11 月估算，仅依据 10 月逐日 PV"
        return label, record
    raw = fetch(f"https://{name}/")
    try:
        report = measure(name, raw, fetch, allow_previous=True)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, etree.LxmlError):
        report = None
    if report:
        if report.get("model") == "prior-weekday":
            return "11 月 PV 估算，依据该主机公开的 10 月逐日计数。11 月没有合格实测。", report
        return "公开计数器月 PV（仅此主机，已核对每日合计）", report
    sparse = load(PUBLIC / "sparse-month.json")["hosts"]
    if name in sparse or name.removeprefix("www.") in load(PUBLIC / "reach-index.json")["rows"]:
        raise ValueError("域名已有排名或链接图记录，请使用网页的域名估算")
    # V34 can still read a dated homepage if a map is absent, malformed or
    # blocked. No additional origin or map path is tried after a validation error.
    from .small_replay import calibration, predict
    from .small_site import home_signals

    home = home_signals(raw, name)
    try:
        snapshot = probe(name, raw, fetch)
        structure(snapshot)
    except (OSError, ValueError, etree.LxmlError):
        snapshot = None
    if snapshot is None and not (home["links"] and (home["datedDays"] or home["archive"])):
        raise ValueError("首页可核对的内容太少，无法估算")
    _, _, pool = calibration()
    result = predict(name, home, snapshot, pool)
    caution = (
        "首页缺少时间线，仅有同类站点的粗略范围，中心值不能用于判断具体流量。"
        if result["group"] == "sparse"
        else "旧站按域名留出回测，19 个同类站中 13 个误差低于 1.8 倍，陌生站可能偏差更大。"
    )
    return (
        "小型独立站月 PV 试算，参考 2026 年 11 月。" + caution,
        result,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--visits", type=int, help="可选，额外提供 2026 年 11 月访问次数")
    parser.add_argument("--seconds", type=int, help="可选，同月访问总时长（秒）")
    args = parser.parse_args()
    try:
        name = homepage(args.url)
        if args.visits is None and args.seconds is None:
            label, result = lookup(name)
        else:
            from .cn_months import INPUT, dwell_estimate, dwell_training

            train = dwell_training(load(INPUT)["sites"], name, "2026-11")
            label = "已知 2026 年 11 月访问次数和总时长的辅助估算（PV）"
            result = dwell_estimate(train, args.visits, args.seconds)
        print(label, json.dumps(result, ensure_ascii=False))
    except (OSError, ValueError, etree.LxmlError) as error:
        parser.error(str(error))
