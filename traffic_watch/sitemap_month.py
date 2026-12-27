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
from .sitemap_scope import Scope


def parse_map(raw, host, alternates=None, *, scope=Scope.STANDARD):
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
        if index and not scope.accepts(host, loc):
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
    if not result or (index and len(result) > scope.value):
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


def read_maps(host, entry, fetch, *, initial=None, locations=None, scope=Scope.STANDARD):
    if scope is Scope.CMS and not scope.accepts(host, entry, entry=True):
        raise ValueError("Unexpected sitemap entry")
    docs = []
    alternates = {}
    total = 0

    def read(url):
        nonlocal total
        raw = initial if url == entry and initial is not None else fetch(url)
        total += len(raw)
        if scope is Scope.CMS and total > 12_000_000:
            raise ValueError("Sitemap collection exceeds the combined size limit")
        index, links = parse_map(raw, host, alternates, scope=scope)
        docs.append(dict(url=url, sha256=sha256(raw).hexdigest()))
        return index, links

    index, links = read(entry)
    if index:
        if entry in links:
            raise ValueError("Sitemap references itself")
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
    if locations is not None:
        locations.update(pages)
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
    # Validate the literal input before any URL parser can silently strip
    # tabs, line breaks or empty query delimiters and contact a different host.
    match = (
        re.fullmatch(
            r"(?:https://)?((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63})/?",
            text,
            re.IGNORECASE | re.ASCII,
        )
        if isinstance(text, str) and len(text) <= 262
        else None
    )
    host = match[1].lower() if match else ""
    if (
        not host
        or len(host) > 253
        or host.endswith((".internal", ".localhost", ".local", ".onion", ".home.arpa"))
    ):
        raise ValueError("请输入公开网站的 HTTPS 首页")
    return host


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


def probe(host, raw=None, fetch=fetch_public, *, locations=None, scope=Scope.STANDARD, robots=b""):
    for entry in scope.entries(host, robots):
        try:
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
                **read_maps(host, entry, fetch, initial=raw_map, locations=locations, scope=scope),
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


def lookup(name, fetch=None, *, forecast_only=False):
    name = homepage(name)
    if fetch is None:
        from .public_information import counter_reader

        fetch = counter_reader(fetch_public)
    # A cold replay must not consult the archive of observed target values.
    if forecast_only:
        return estimate_unknown(name, fetch, forecast_only=True)

    sites = load(STUDIES / "cn-months.json")["sites"]
    # Keep the new measurements out of the frozen training pool.
    external = load(STUDIES / "cn-external.json")["sites"]
    extra = load(STUDIES / "cn-extra-months.json")["sites"]
    verified = load(STUDIES / "cn-verified.json")["sites"]
    followup = load(STUDIES / "cn-followup.json")["sites"]
    transfer = load(STUDIES / "cn-transfer.json")["sites"]
    known = [
        site
        for cohort in (sites, external, extra, verified, followup, transfer)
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
        history = load(PUBLIC / "cn-history.json")["rows"]
        if name not in transfer:
            # A second publication contains both new domains and earlier
            # evidence for the original trackers. New domains are loaded above.
            history += load(PUBLIC / "cn-transfer.json")["rows"]
        for row in history:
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
    series = load(PUBLIC / "publisher-series.json").get(name)
    if series:
        label = {
            "cloudflare-rum-site": "站主公开的浏览器载入次数，UTC 项目口径，可能抽样，未按主机筛选，不含地区未知记录",
            "publisher-host": "按主机统计的 GA4 浏览量，统计时区、逐日明细未公布",
            "counter-project": "Statcounter 项目每日浏览量合计，可能跨域，时区未公布，不能确认零值日的统计覆盖",
            "publisher-property": "百度统计网站月度 PV，已核对逐日合计，统计时区与主机过滤条件未公布",
            "edge-zone": "Cloudflare 区域月度 PV，UTC 自然月，可能包括其他主机及机器人",
        }[series["scope"]]
        if series["provider"] == "Fangtuo":
            label = "站方自建计数，UTC+8，仅计已安装脚本的页面，未按主机筛选"
        if series["provider"] == "Plausible":
            label = "Plausible 站点月度 PV，UTC+8，未导入其他来源，未按主机筛选"
        return label, series
    owner = load(PUBLIC / "publisher-months.json").get(name)
    if owner:
        return "站主披露的整站月度 PV，时区、日覆盖和主机边界未核实", owner
    application = load(PUBLIC / "playlist-utc.json")
    if name == application["canonicalHost"]:
        return "网页应用月度 PV，UTC 自然月，未按主机筛选", dict(
            source=application["source"],
            months=application["monthlyPageviews"],
        )
    return estimate_unknown(name, fetch, forecast_only=False)


def estimate_unknown(name, fetch, *, forecast_only):
    """Inspect a public homepage with the same evidence budget as a new domain."""
    from functools import cache

    from .public_month import measure

    raw = fetch(f"https://{name}/")
    locations = set()

    @cache
    def read_structure():
        # Share the same validated map with the dashboard and the structural
        # fallback. Cache failures too, so neither path can trigger a retry.
        try:
            snapshot = probe(name, raw, fetch, locations=locations)
            structure(snapshot)
        except (OSError, ValueError, etree.LxmlError):
            locations.clear()
            return None
        return snapshot

    def sitemap_links():
        read_structure()
        return locations

    try:
        report = measure(
            name,
            raw,
            fetch,
            prior_only=forecast_only,
            allow_previous=not forecast_only,
            sitemap_links=sitemap_links,
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError, etree.LxmlError):
        report = None
    recorded = None
    note = ""
    if report and ("incompleteMonth" in report or report.get("model") == "reported-only"):
        note = "另列本月计数器已记录的 PV，部分日期缺失或为零，无法确认整月采集情况。"
    if report and report.get("model") in ("recorded-only", "reported-only"):
        recorded, report = report, None
    if report:
        if report.get("model") in ("prior-weekday", "partial-weekday"):
            if "weekCheck" in report:
                candidate = report["weekCheck"]["compatibleEstimate"]
                if candidate is None:
                    note += (
                        "上月四周波动较大，无法找到一个对四种延续情景误差都低于 1.8 倍的整数估值。"
                    )
                elif candidate != report["estimate"]:
                    note += "另列仅针对上月四种延续情景的试算值，实际误差可能更大。"
            basis = "部分日期" if report["model"] == "partial-weekday" else "完整自然月"
            status = "未查询 11 月实测。" if forecast_only else "未取得合格的 11 月实测。"
            return f"11 月 PV 估算，依据该主机公开的 10 月计数（{basis}）。{status}{note}", report
        return "公开计数器月 PV（仅此主机，已核对每日合计）", report
    if recorded and recorded["model"] == "recorded-only":
        note += "另列按上月记录折算的 recordedProjection，缺失日期的采集情况未知。"
    sparse = load(PUBLIC / "sparse-month.json")["hosts"]
    if name in sparse or name.removeprefix("www.") in load(PUBLIC / "reach-index.json")["rows"]:
        if recorded:
            return "此处没有可靠的全站估值。" + note, recorded
        raise ValueError("域名已有排名或链接图记录，请使用网页的域名估算")
    # V36 can still read a dated homepage if a map is absent, malformed or
    # blocked. No additional origin or map path is tried after a validation error.
    from .small_capacity import panel
    from .small_public import display
    from .small_site import home_signals

    home = home_signals(raw, name)
    snapshot = read_structure()
    if snapshot is None and not (home["links"] and (home["datedDays"] or home["archive"])):
        if recorded:
            return "没有可靠的全站估值。" + note, recorded
        raise ValueError("首页可核对的内容太少，无法估算")
    reference = panel()
    result = display(name, home, snapshot, reference[2])
    caution = {
        "sparse": "首页缺少时间线，中心值仅反映同类站的量级。",
        "thin": "首页可见路径很少，同类站样本有限。",
        "feed": "按首页与可用地图估算，实测可能超出参考范围。",
    }[result["group"]]
    if result["caution"] == "no-map":
        caution += "未取得可用的站点地图。"
    elif result["caution"] == "extrapolation":
        caution += "部分信号超出参考站范围，误差可能较大。"
    if result["group"] == "sparse":
        from .small_undated import compare_navigation

        result.update(compare_navigation(name, home, snapshot, reference, result))
        if "sensitivity" in result:
            caution += (
                "另列导航结构实验值，尚未在新站上独立验证。"
                "压力范围包含两类参考站的极值，不能当作置信区间。"
            )
    if recorded:
        if recorded["model"] == "reported-only":
            result["incompleteMonth"] = recorded
        else:
            result["recordedCounter"] = recorded
        caution += note
    result["model"] = "home-structure"
    return (
        "小型独立站月 PV 试算，参考 2026 年 11 月。"
        "仅依据页面结构，低活跃站的流量可能被严重高估，参考范围不保证覆盖实测。" + caution,
        result,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--structure-only",
        action="store_true",
        help="只读目标站公开首页与同站地图，不读计数器、历史流量或排名",
    )
    mode.add_argument(
        "--forecast-only",
        action="store_true",
        help="只用上月公开计数或网站结构估算 11 月，跳过目标月查表和请求",
    )
    parser.add_argument(
        "--cms-maps",
        action="store_true",
        help="搭配 --structure-only，尝试站内 CMS 地图，最多读取八份子地图",
    )
    parser.add_argument(
        "--product-check",
        action="store_true",
        help="搭配 --structure-only，另列产品站实验值，不增加联网请求",
    )
    parser.add_argument(
        "--activity-check",
        action="store_true",
        help="搭配 --structure-only，另列 V40 结构实验值，不增加联网请求",
    )
    parser.add_argument("--visits", type=int, help="可选，额外提供 2026 年 11 月访问次数")
    parser.add_argument("--seconds", type=int, help="可选，同月访问总时长（秒）")
    args = parser.parse_args()
    if args.activity_check and not args.structure_only:
        parser.error("--activity-check 需要 --structure-only")
    if args.product_check and not args.structure_only:
        parser.error("--product-check 需要 --structure-only")
    if args.cms_maps and not args.structure_only:
        parser.error("--cms-maps 需要 --structure-only")
    try:
        name = homepage(args.url)
        if args.visits is None and args.seconds is None:
            if args.structure_only:
                from .cold_start import lookup as structural_lookup

                label, result = structural_lookup(
                    name,
                    cms_maps=args.cms_maps,
                    product_check=args.product_check,
                    activity_check=args.activity_check,
                )
            else:
                label, result = lookup(name, forecast_only=args.forecast_only)
        else:
            if args.forecast_only or args.structure_only:
                parser.error("预测模式不能传入访问次数或时长")
            from .cn_months import INPUT, dwell_estimate, dwell_training

            train = dwell_training(load(INPUT)["sites"], name, "2026-11")
            label = "已知 2026 年 11 月访问次数和总时长的辅助估算（PV）"
            result = dwell_estimate(train, args.visits, args.seconds)
        print(label, json.dumps(result, ensure_ascii=False))
    except (OSError, ValueError, etree.LxmlError) as error:
        parser.error(str(error))
