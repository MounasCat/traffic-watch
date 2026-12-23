"""Verify a publisher's Plausible calendar and two precommitted November forecasts.

Only a public property's unfiltered native pageviews are eligible. The historical
series is a separate sensitivity check, never additional independent test sites.
"""

import argparse
import json
from calendar import monthrange
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path

from lxml import html

from . import pgsty_transfer as transfer
from .io import json_bytes, write_json
from .previous_month import project
from .signal_sources import STUDIES, load
from .small_site import AS_OF

OUTPUT = STUDIES / "plausible-months.json"
START = "2025-12"
PRIOR = "2026-10"
TARGET = "2026-11"
METRIC = "pageviews"
SCOPE = "Plausible property"

# Each entry binds the anonymous dashboard to its publisher, the two prediction
# locks and the raw calendar responses. Keep additional properties separate.
SITES = {
    "xuanwo.io": {
        "source": "https://plausible.io/xuanwo.io",
        "publisher": "https://github.com/Xuanwo/blog/blob/0cacf9ae1c01fa1ae6eae2ee43894bc278332732/content/2020/17-privacy.md",
        "timezone": "UTC+08:00",
        "imports": False,
        "nativeStatsBegin": "2020-12-01",
        "dashboardAt": "2026-12-23T18:53:19.788566+00:00",
        "dashboardSha256": "c70bfd9f83ffb3413e6ba24ec497ff6b4d5a4608f611efbf7c5a9cf0a166e191",
        "script": "https://plausible.io/js/dashboard-8457c298421ca20f5950923d86acd4e2.js?vsn=d",
        "scriptSha256": "3c2fee9348a4d007536a8186128ce66f4fe4f44cc58f21bad53c666d13f1bf64",
        "tracker": "https://plausible.io/js/plausible.js",
        "responses": {
            "yearDays": {
                "at": "2026-12-23T18:56:57.750118+00:00",
                "sha256": "c9a5f1f11df3e9f6bb18d5f762ef03d157859cf64921a9ecf3f68f5ae1a7a31f",
            },
            "yearMonths": {
                "at": "2026-12-23T18:57:01.418348+00:00",
                "sha256": "a4f4418de335a4c554dcfff4de111caa066ece049ee17d5189acbd1c6df6639a",
            },
            "octoberDays": {
                "at": "2026-12-23T18:54:43.878983+00:00",
                "sha256": "b8fb6da5520e4d39890da51eb59b11d002451183eaf083adc2f7d04c481f807c",
            },
            "octoberTotal": {
                "at": "2026-12-23T18:54:46.440236+00:00",
                "sha256": "0ae7c52787c8f7b47f9c219da3f256befb87ae6269869912ab0993efd743998e",
            },
            "novemberDays": {
                "at": "2026-12-23T18:56:24.146369+00:00",
                "sha256": "30fca0091164c0ef0ec4db977fbb6ae42a320cd3095b28d97220faa665b0a3ab",
            },
            "novemberTotal": {
                "at": "2026-12-23T18:56:27.258475+00:00",
                "sha256": "fbe66043225ac8847fbe72c11bc68e2416024c352b1aa612ab9af1e6465239a3",
            },
        },
        "locks": {
            "structure": {
                "file": "small-lock-plausible-01.json",
                "commit": "a1058e604aeed8e4bb846f4bf4959230a43799d6",
                "sha256": "7450a3db72b32255d4cddbc95de80e5aed306c56da467dbe39e74ad43e6c9ade",
            },
            "prior": {
                "file": "plausible-prior-01.json",
                "commit": "83ff934926a5eb6de5b14796890dfcba6f29a09d",
                "sha256": "cf92ef6aefd26b6c2edebc0139a4d569ff084861f73ee91e12fdf6583583ef46",
            },
        },
        "monthsSha256": "805db4144693d3033503303eefc7f0272e578f25d8f2e6b34b43ce70e665b4a8",
    }
}


def checked(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Changed source or forecast lock: {path.name}")
    return raw


def calendar_labels(first, last, unit):
    """Plausible labels month buckets by their first day in the property's time zone."""
    start = date.fromisoformat(first + "-01")
    end = date.fromisoformat(last + "-01")
    end = end.replace(day=monthrange(end.year, end.month)[1])
    if unit not in ("day", "month", "total") or start > end:
        raise ValueError("Invalid calendar interval")
    if unit == "total":
        return start, end, []
    dates = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    return start, end, [str(day) for day in dates if unit == "day" or day.day == 1]


def unpack(data, host, first, last, unit):
    """Use the effective query returned by Plausible, including exact report-day bounds."""
    start, end, labels = calendar_labels(first, last, unit)
    query, meta, rows = data["query"], data["meta"], data["results"]
    if (
        query["site_id"] != host
        or query["metrics"] != [METRIC]
        or query["date_range"] != [f"{start}T00:00:00+08:00", f"{end}T23:59:59+08:00"]
        or query["filters"] != []
        or query["dimensions"] != ([f"time:{unit}"] if labels else [])
        or query["include"].get("imports")
        or query["include"].get("compare")
        or meta.get("imports_included")
    ):
        raise ValueError("Unexpected property, metric, date bounds, filters or imports")
    if labels:
        if (
            meta["partial_time_labels"] != []
            or meta["time_labels"] != labels
            or meta["time_label_result_indices"] != list(range(len(labels)))
            or [r["dimensions"] for r in rows] != [[day] for day in labels]
        ):
            raise ValueError("Missing, duplicate, unordered or incomplete calendar buckets")
    elif meta["imports_included"] is not False or len(rows) != 1 or rows[0]["dimensions"] != []:
        raise ValueError("Expected a single native total")
    counts = []
    for row in rows:
        [count] = row["metrics"]
        if type(count) is not int or count < 0:
            raise ValueError("Expected a nonnegative integer PV count")
        counts.append(count)
    return counts


def from_cache(host, source, cache):
    """Match a year of dates and monthly buckets to the two separate monthly queries."""

    def read(key, first, last, unit):
        digest = source["responses"][key]["sha256"]
        data = json.loads(checked(cache / digest, digest))
        return unpack(data, host, first, last, unit)

    days = read("yearDays", START, TARGET, "day")
    totals = read("yearMonths", START, TARGET, "month")
    _, _, labels = calendar_labels(START, TARGET, "month")
    months = {}
    offset = 0
    for label, total in zip(labels, totals, strict=True):
        first = date.fromisoformat(label)
        length = monthrange(first.year, first.month)[1]
        months[label[:7]] = dict(days=length, pageviews=total, daily=days[offset : offset + length])
        offset += length
    for month, name in [(PRIOR, "october"), (TARGET, "november")]:
        daily = read(name + "Days", month, month, "day")
        [total] = read(name + "Total", month, month, "total")
        if months[month] != dict(days=len(daily), pageviews=total, daily=daily):
            raise ValueError(f"The annual and single-month responses disagree in {month}")
    return months


def validate(months, source, earlier):
    """Verify every day against the projection pinned to the weekday forecast."""
    _, _, labels = calendar_labels(START, TARGET, "month")
    if sorted(months) != [label[:7] for label in labels]:
        raise ValueError("Wrong monthly coverage")
    for month, item in months.items():
        _, _, expected = calendar_labels(month, month, "day")
        days, total, daily = item["days"], item["pageviews"], item["daily"]
        if (
            days != len(expected)
            or days != len(daily)
            or any(type(v) is not int or v < 0 for v in [total, *daily])
            or sum(daily) != total
        ):
            raise ValueError(f"Invalid calendar or inconsistent monthly PV in {month}")
    if months[PRIOR]["daily"] != earlier:
        raise ValueError("October differs from the prior lock")
    canonical = json.dumps(months, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if sha256(canonical.encode()).hexdigest() != source["monthsSha256"]:
        raise ValueError("Changed Plausible calendar")


def check_dashboard(host, source, receipt):
    """A minimal public dashboard receipt avoids retaining full HTML or session metadata."""
    bindings = {
        "source": source["publisher"],
        "url": source["source"],
        "at": source["dashboardAt"],
        "sha256": source["dashboardSha256"],
        "js": source["script"],
        "jsSha256": source["scriptSha256"],
    }
    attributes = {
        "domain": host,
        "offset": "28800",
        "native-stats-begin": source["nativeStatsBegin"],
        "logged-in": "false",
        "current-user-role": "public",
        "is-consolidated-view": "false",
        "limited-to-segment-id": "null",
    }
    if any(receipt.get(k) != v for k, v in bindings.items()) or any(
        receipt["meta"].get(k) != v for k, v in attributes.items()
    ):
        raise ValueError("Dashboard source, public role, segment or reporting offset changed")


def replay(host, source, cache=None):
    """Reproduce and check both forecasts before opening the November evidence."""

    def lock(name):
        ref = source["locks"][name]
        return json.loads(checked(STUDIES / ref["file"], ref["sha256"]))

    if (
        source["timezone"] != "UTC+08:00"
        or source["imports"] is not False
        or source["source"] != f"https://plausible.io/{host}"
        or date.fromisoformat(source["nativeStatsBegin"]) > date.fromisoformat(START + "-01")
    ):
        raise ValueError("Unexpected dashboard source, reporting time zone or native coverage")
    structure = lock("structure")
    sites = structure["sites"]
    if structure["asOf"] != AS_OF.isoformat() or set(sites) != {host}:
        raise ValueError("Unexpected site or feature cutoff")
    if cache is None:
        predictions = transfer._from_features(sites)
    else:
        # Rebuild from the anonymous homepage only. The chart script is never executed.
        predictions = transfer._from_pages(sites, cache / "docs")
        page = (cache / "docs" / sites[host]["home"]["homeSha256"]).read_bytes()
        tree = html.fromstring(page, parser=html.HTMLParser(no_network=True))
        trackers = tree.xpath("//script[@src=$url]/@data-domain", url=source["tracker"])
        if trackers != [host]:
            raise ValueError("Homepage does not confirm the dashboard domain")
        check_dashboard(host, source, load(cache / f"plausible-{host}.json"))
        checked(cache / source["scriptSha256"], source["scriptSha256"])
    if predictions != sites:
        raise ValueError("Structure predictions differ from their lock")

    prior = lock("prior")
    earlier = prior["earlier"]
    days = earlier["days"]
    expected = dict(
        host=host,
        month=PRIOR,
        timezone=source["timezone"],
        offset=28800,
        source=source["source"],
        scope=SCOPE,
        metric=METRIC,
        imports=False,
        days=days,
        pageviews=sum(days),
    )
    for field in ("daily", "total"):
        ref = source["responses"]["octoberDays" if field == "daily" else "octoberTotal"]
        expected[field + "Sha256"] = ref["sha256"]
        expected[field + "At"] = ref["at"]
    forecast = project(days)
    if prior != dict(earlier=expected, month=TARGET, method="prior-weekday", estimate=forecast):
        raise ValueError("Prior daily series or weekday projection differs from its lock")
    return sites[host], days, forecast


def observations(host, frozen, months, weekday):
    """Only November has a locked weekday forecast. Older months test time sensitivity."""
    rows = []
    for month, item in sorted(months.items()):
        days = item["days"]
        row = dict(
            host=host, month=month, actual=item["pageviews"], **transfer.scaled(frozen, days)
        )
        if month == TARGET:
            row["weekday"] = weekday
        else:
            previous = date.fromisoformat(month + "-01") - timedelta(days=1)
            prior = months.get(previous.isoformat()[:7])
            row["previous"] = round(prior["pageviews"] * days / prior["days"]) if prior else None
        rows.append(row)
    return rows


def build(cache=None):
    locks = {host: replay(host, source, cache) for host, source in SITES.items()}
    published = load(OUTPUT)["sites"] if cache is None else None
    sites = {}
    target, history = [], []
    for host, source in SITES.items():
        frozen, earlier, weekday = locks[host]
        months = (
            published[host]["months"] if published is not None else from_cache(host, source, cache)
        )
        validate(months, source, earlier)
        rows = observations(host, frozen, months, weekday)
        target.append(rows[-1])
        history.extend(rows[:-1])
        sites[host] = dict(source, months=months, forecast=rows[-1])

    def score(rows, extra):
        return {k: transfer.metrics(rows, k) for k in (*transfer.DESIGNS, extra)}

    return dict(
        metric=METRIC,
        scope=SCOPE,
        targetMonth=TARGET,
        sites=sites,
        checks=dict(target=score(target, "weekday"), history=score(history, "previous")),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Local response files, chart JS and docs/ cache")
    parser.add_argument("--check", action="store_true", help="Compare the published replay offline")
    args = parser.parse_args()
    report = build(args.cache)
    if args.check:
        if json_bytes(report) != OUTPUT.read_bytes():
            parser.error("Outdated Plausible study")
    else:
        write_json(OUTPUT, report)
    for host, source in report["sites"].items():
        print(host, len(source["months"]), "months", source["forecast"])


if __name__ == "__main__":
    main()
