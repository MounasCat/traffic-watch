"""Replay a locked, site-disjoint URL-only test and publish reconciled counter totals."""

import argparse
import hashlib
import re
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np

from .cn_months import INPUT as ORIGINAL
from .cn_months import case, previous_case, summary, validate_sites
from .external_model import blind_pair
from .io import write_json
from .signal_sources import PUBLIC, STUDIES, load
from .sitemap_month import forecast, home_links, homepage, read_maps, structure, training

INPUT = STUDIES / "cn-external.json"
OUTPUT = PUBLIC / "cn-external.json"
MONTH = "2026-11"
SCOPES = {
    "blog": "中文个人站",
    "content": "中文内容站",
    "tool": "中文工具站",
    "product": "商业产品网站（不含应用）",
}


def read_source(ref, cache):
    digest = ref["sha256"]
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Invalid source digest")
    if cache is not None:
        raw = (cache / digest).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Changed evidence")
        return raw


def validate_source(host, site, cache):
    """Keep exactly one hostname, one tracker and one public dashboard per site."""
    if homepage(host) != host or list(site["source"]) != [host]:
        raise ValueError("Ambiguous observation host")
    refs = site["source"][host]
    if (
        not 1 <= len(refs) <= 2
        or not re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", site["tracker"])
        or type(site["filing"]) is not bool
        or not site["title"].strip()
    ):
        raise ValueError("Invalid observation")
    linked = len(refs) == 2 and bool(
        re.fullmatch(
            rf"https://{re.escape(host)}/(?:about|stats|statistics|analytics)(?:/|\.html|/index\.html)?",
            refs[1]["url"],
        )
    )
    if (
        len(refs) == 2
        and not linked
        and not re.fullmatch(
            r"https://raw\.githubusercontent\.com/[\w.-]+/[\w.-]+/[a-f0-9]{40}/[^?#]+",
            refs[1]["url"],
        )
    ):
        raise ValueError("Expected a pinned source")
    # The shared dashboard and all daily and monthly calls must use one region.
    prefixes = set()
    for row in site["months"].values():
        part = row["hosts"][host]
        if type(row["pageviews"]) is not int or type(part["pageviews"]) is not int:
            raise ValueError("Expected integer PV counts")
        for key in ("stats", "daily"):
            prefixes.add(urlsplit(part[key]["url"]).path.split("/api/")[0])
    cloud = urlsplit(site["share"]).netloc == "cloud.umami.is"
    allowed = {"/analytics/us", "/analytics/eu"} if cloud else {""}
    if len(prefixes) != 1 or not prefixes <= allowed:
        raise ValueError("Unmatched counter region")
    sources = [read_source(ref, cache) for ref in refs]
    if cache is not None:
        if linked:
            from .public_month import dashboard, linked_pages

            report = dashboard(sources[0], host, linked=sources[1])
            if (
                refs[1]["url"] not in linked_pages(sources[0], host)
                or not report
                or report[2:] != (site["tracker"], site["share"])
            ):
                raise ValueError("No explicit same-host link to the installed counter")
        # The owner can link a panel from another page or its public source.
        # A share link by itself is insufficient to identify the tracked host.
        if (
            site["tracker"].encode() not in sources[0]
            or b"data-website-id" not in sources[0]
            or site["share"].encode() not in sources[-1]
        ):
            raise ValueError("Unmatched dashboard or homepage tracker")
    if "map" not in site:
        return
    snapshot = site["map"]
    structure(snapshot)
    docs = snapshot["documents"]
    if (
        snapshot["homeSha256"] != refs[0]["sha256"]
        or not 1 <= len(docs) <= 5
        or urlsplit(docs[0]["url"]).path not in ("/sitemap.xml", "/sitemap-index.xml")
    ):
        raise ValueError("Invalid map or homepage")
    files = {}
    for doc in docs:
        url = doc["url"]
        if url in files or not re.fullmatch(
            rf"https://{re.escape(host)}/(?:[\w-]+/)*sitemap[\w-]*\.xml", url
        ):
            raise ValueError("Unexpected sitemap source")
        files[url] = read_source(doc, cache)
    if cache is not None:
        rebuilt = read_maps(host, docs[0]["url"], files.__getitem__)
        if rebuilt | home_links(sources[0], host) != snapshot:
            raise ValueError("Sitemap features changed")


def validate(data, original, cache=None):
    sites = validate_sites(data, cache, groups=SCOPES)
    names = {h.removeprefix("www.") for s in original.values() for h in s["source"]}
    trackers = {s["tracker"] for s in original.values()}
    for h, s in sites.items():
        if h.removeprefix("www.") in names or s["tracker"] in trackers:
            raise ValueError("Holdout overlaps the original study")
        validate_source(h, s, cache)
    return sites


def observations(sites):
    rows = []
    for h, s in sites.items():
        scope = SCOPES[s["group"]]
        scope += " · 首页展示备案号" if s["filing"] else " · 境内归属未核实"
        for m, record in sorted(s["months"].items()):
            pv = record["pageviews"]
            rows.append(
                dict(
                    host=h,
                    name=s["title"],
                    metric="月度 PV",
                    scope=scope,
                    period=m,
                    value=format(pv, ","),
                    url=s["share"],
                    kind="Umami 公开统计",
                    quote=f"{h} {pv:,}。北京时间逐日合计与完整自然月统计一致。",
                    hosts=[h],
                    monthlyPv=pv,
                )
            )
    return rows


def gate(rows):
    """Apply the prespecified promotion criteria before rounding summary metrics."""
    if len(rows) < 5 or len({row["host"] for row in rows}) != len(rows):
        return False

    def metrics(field):
        errors = np.abs(np.log([r[field] / r["actual"] for r in rows]))
        misses = sum(5 * max(r[field], r["actual"]) >= 9 * min(r[field], r["actual"]) for r in rows)
        return np.array([misses, *np.quantile(errors, [0.5, 0.9])])

    return bool(np.all(metrics("estimate") <= metrics("baseline")))


def evaluate(sites, pool, ranked):
    """Evaluate each unseen site once. Never add earlier holdout months to the fit."""
    cold, previous, excluded = [], [], {}
    for h, s in sites.items():
        for m in sorted(s["months"]):
            if trial := previous_case(h, s, m):
                previous.append(trial)
        if MONTH not in s["months"]:
            excluded[h] = "noMonth"
            continue
        if h in ranked or h.removeprefix("www.") in ranked:
            excluded[h] = "rank"
            continue
        if "map" not in s:
            excluded[h] = "missing"
            continue
        snapshot = s["map"]
        pair = blind_pair(pool, h, snapshot)
        if pair is None:
            excluded[h] = "outside"
            continue
        baseline = forecast(pool, h, snapshot)
        if pair[0] != baseline["estimate"]:
            raise ValueError("Production and replay disagree")
        row = case(h, MONTH, s["months"][MONTH]["pageviews"], pair, s["share"])
        row.update(
            support="structure",
            map=snapshot["documents"][0]["url"],
            **{k: snapshot[k] for k in ("pages", "content", "directories", "links")},
            low=baseline["low"],
            high=baseline["high"],
        )
        cold.append(row)
    cases = {"external": cold, "externalPrevious": previous}
    checks = {k: summary(v) for k, v in cases.items() if v}
    coverage = dict(
        sites=sum(MONTH in s["months"] for s in sites.values()),
        estimated=len(cold),
        inInterval=sum(r["low"] <= r["actual"] <= r["high"] for r in cold),
        excluded=excluded,
    )
    return dict(
        rows=observations(sites),
        cases=cases,
        checks=checks,
        coverage=coverage,
        passed=gate(cold),
    )


def build(cache=None):
    original = load(ORIGINAL)["sites"]
    sites = validate(load(INPUT), original, cache)
    sparse = load(PUBLIC / "sparse-month.json")["hosts"]
    pool = training(original, sparse, structured=True)
    ranked = set(sparse) | set(load(PUBLIC / "reach-index.json")["rows"])
    return evaluate(sites, pool, ranked)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Optional response bytes named by SHA-256")
    parser.add_argument("--check", action="store_true", help="Compare with the published snapshot")
    args = parser.parse_args()
    results = build(args.cache)
    if args.check:
        if results != load(OUTPUT):
            parser.error("Published results do not match the holdout study")
    else:
        write_json(OUTPUT, results)
    print({key: results[key] for key in ("checks", "coverage", "passed")})
