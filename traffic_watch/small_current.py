"""Re-evaluate the released URL path on previously disclosed primary hosts.

The discovery repair was developed after the outcomes were known. Even when
every original document is available this is a regression test, not a new blind
trial. The optional document replay substitutes a matching share descriptor
because production dashboard tokens must never be saved.
"""

import argparse
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit

from . import cn_discovery, cn_followup, cn_second_lock, small_automatic, small_capacity
from .cn_external import read_source
from .cn_months import read_aggregates
from .cn_verified import point_metrics
from .io import write_json
from .previous_month import BEFORE, CURRENT
from .public_information import candidate
from .signal_sources import STUDIES, load
from .sitemap_month import lookup

INFO = STUDIES / "small-information.json"
RESULTS = STUDIES / "small-current.json"


def primary():
    rows = []
    for cohort in (cn_followup, cn_second_lock):
        sources = load(cohort.INPUT)["sites"]
        for r in load(cohort.RESULTS)["rows"]:
            if r["cohort"] == "primary" and r["month"] == CURRENT:
                rows.append((r, sources[r["host"]]))
    if len({r["host"].removeprefix("www.") for r, _ in rows}) != len(rows):
        raise ValueError("Repeated evaluation domain")
    return rows


def october(host, site):
    """Select only a verified previous month or a separately pinned incomplete one."""
    if BEFORE in site["months"]:
        part = site["months"][BEFORE]["hosts"][host]
        return part, part["days"]
    partial = load(STUDIES / "small-partial.json")["sites"].get(host)
    if partial:
        return partial, partial["signal"]
    for prefix, locks in (
        ("hosted", cn_second_lock.HOSTED),
        ("components", cn_second_lock.COMPONENTS),
        ("automatic", cn_second_lock.PIPELINES),
    ):
        for batch in locks:
            plan = load(STUDIES / f"small-{prefix}-{batch}.json")["sites"].get(host)
            if plan and plan.get("days"):
                return plan["responses"], plan["days"]
    return None, None


def project(host, site, cache=None):
    part, days = october(host, site)
    if not part:
        return None, None
    if len(days) != 31:
        raise ValueError("Expected all October date slots")
    raw = read_aggregates(site, host, BEFORE, part, cache)
    if not raw:
        bins = [{"x": f"{BEFORE}-{d:02d}", "y": v} for d, v in enumerate(days, 1) if v is not None]
        raw = [{"pageviews": sum(r["y"] for r in bins)}, {"pageviews": bins}]
    method, check, value = small_automatic.project(host, *raw)
    if check != days:
        raise ValueError("Released prior and archived October responses differ")
    return method, value


def replay_documents(host, site, cache):
    """Run the actual forecast-only URL code. Serve only archived October requests."""
    home = f"https://{host}/"
    refs = site["source"][host]
    widgets = load(cn_discovery.WIDGETS).get(host, [])
    info = load(INFO).get(host)
    pages = [*refs, *widgets, *site.get("map", {}).get("documents", [])]
    if info:
        pages.extend([info["page"], info["robots"]])
    documents = {r["url"]: r for r in pages}
    part, _ = october(host, site)
    share = urlsplit(site["share"])
    key = share.path.split("/share/")[1].split("/")[0]
    aggregates = {}
    if part:
        read_aggregates(site, host, BEFORE, part)
        aggregates = {part[k]["url"]: part[k] for k in ("stats", "daily")}
    bases = {url.split("/api/")[0] for url in aggregates}
    meta = {f"{base}/api/share/{key}" for base in bases}
    visited = []

    def fetch(url, headers=None):
        visited.append(url)
        if headers:
            if url not in aggregates or headers.get("x-umami-share-token") != "offline":
                raise AssertionError("The replay requested an unapproved aggregate")
            return read_source(aggregates[url], cache)
        if url in meta:
            return json.dumps(dict(domain=host, websiteId=site["tracker"], token="offline"))
        # An unqualified cloud link can first resolve in the wrong region.
        if (
            url == f"https://cloud.umami.is/analytics/us/api/share/{key}"
            and "https://cloud.umami.is/analytics/eu" in bases
        ):
            raise HTTPError(url, 404, "No archive for this region", {}, None)
        if (
            url == home + "sitemap.xml"
            and home + "sitemap-index.xml" in documents
            and url not in documents
        ):
            raise HTTPError(url, 404, "Index only", {}, None)
        if url not in documents:
            raise AssertionError("Undocumented request in archived replay")
        if documents[url].get("status") == 404:
            raise HTTPError(url, 404, "Archived absence", {}, None)
        return read_source(documents[url], cache)

    _, report = lookup(host, fetch, forecast_only=True)
    if report["model"] == "home-structure":
        route = "structure"
    elif info and info["page"]["url"] in visited:
        route = "sitemap"
    elif widgets and widgets[-1]["url"] in visited:
        route = "repository"
    elif len(refs) == 2 and refs[1]["url"] in visited:
        route = "linked"
    else:
        route = "home"
    return route, report["model"], report["estimate"]


def build(cache=None):
    """Use locked discovery decisions by default. With a cache, re-run all extraction."""
    archived = {r["host"]: r["route"] for r in load(cn_discovery.RESULTS)["rows"]}
    info = load(INFO)
    originals = cn_followup.forecasts() | cn_followup.forecasts(cn_second_lock.LOCKS)
    _, _, pool = small_capacity.panel()
    results = []
    for r, site in primary():
        host = r["host"]
        fixed = originals[host]
        if list(site["source"]) != [host]:
            raise ValueError("One host required")
        route = r.get("latestRoute", archived.get(host))
        if host in info:
            address = info[host]["page"]["url"]
            if route != "absent" or not candidate(host, [address]) or not fixed["map"]:
                raise ValueError("Not eligible for the one-page repair")
            route = "sitemap"
        method, value = project(host, site, cache)
        if route not in ("home", "linked", "repository", "sitemap") or not value:
            route, method = "structure", "home-structure"
            value = small_capacity.predict(host, fixed["home"], fixed["map"], pool)["estimate"]
        if cache and replay_documents(host, site, cache) != (route, method, value):
            raise ValueError(f"CLI document replay differs for {host}")
        # Keep both original blind decisions and the current repaired code.
        results.append(
            dict(
                host=host,
                filing=r["filing"],
                route=route,
                method=method,
                actual=r["actual"],
                first=r["v36"],
                estimate=value,
            )
        )
    if set(info) != {r["host"] for r in results if r["route"] == "sitemap"}:
        raise ValueError("Unexpected extra information page")
    checks = dict(
        original=point_metrics(results, "first"),
        current=point_metrics(results, "estimate"),
        filing=point_metrics([r for r in results if r["filing"]], "estimate"),
        prior=point_metrics([r for r in results if r["route"] != "structure"], "estimate"),
        cold=point_metrics([r for r in results if r["route"] == "structure"], "estimate"),
    )
    return dict(month=CURRENT, prior=BEFORE, retrospective=True, checks=checks, rows=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = build(args.cache)
    if args.check:
        if report != load(RESULTS):
            parser.error("Outdated published discovery replay")
    else:
        write_json(RESULTS, report)
    print(report["checks"])
