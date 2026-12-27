"""Compare two frozen structure-only forecasts on identical opportunities."""

import argparse
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from . import cold_cadence, cold_reference, cold_replay, cold_start
from .counter_51 import digest, month_dates
from .io import write_json
from .signal_sources import STUDIES, load
from .sitemap_month import homepage
from .small_site import MONTH
from .small_snapshot import load_snapshot, validate_site

RESULTS = STUDIES / "cold-pairs.json"
BATCHES = {
    "01": "3565b455e11d790c2eaf477949602b864be011eb309bdcb68849b5b428e1fb3e",
    "02": "81d37b495427c3e6d0a133c64554f678e2ce90f0564500ffdf9a39d52a430e7c",
    "03": "2cc028750bda4fae33d268b8c66bd249a08f9a02534b7349ad883ddc34924fee",
    "04": "72bcfd41a8a895fd29847c282ce7e9deaafbfd9c8b967a07da3970d3fa291462",
}


def verify_capture(host, capture, cache=None, *, legacy_filing=False):
    """Replay a pair without traffic data and keep first-attempt availability."""
    if homepage(host) != host or set(capture) != {
        "site",
        "via",
        "history",
        "context",
        "primary",
        "challenger",
    }:
        raise ValueError("Unexpected capture fields")
    attempts = capture["history"]
    if not attempts:
        raise ValueError("Missing attempts")
    previous = None
    for attempt in attempts:
        if set(attempt) != {"at", "responses", "estimate", "reason"} or not attempt["responses"]:
            raise ValueError("Incomplete acquisition record")
        when = datetime.fromisoformat(attempt["at"])
        if not when.tzinfo or (previous and previous > when):
            raise ValueError("Invalid acquisition order")
        previous = when

    site = capture["site"]
    if site is None:
        if (
            any(capture[k] is not None for k in ("via", "context", "primary", "challenger"))
            or attempts[-1]["reason"] != "unavailable"
            or attempts[-1]["estimate"] is not None
        ):
            raise ValueError("Estimate lacks a homepage")
        return
    validate_site(host, site, cache, legacy_filing=legacy_filing)
    if attempts[-1]["at"] != site["capturedAt"]:
        raise ValueError("Different capture time")
    context = capture["context"]
    cold_cadence.check(context, site["home"])
    if cache:
        raw = (cache / site["home"]["homeSha256"]).read_bytes()
        if cold_cadence.evidence(raw, host) != context:
            raise ValueError("Different page aggregates")
    primary = cold_start.forecast(host, site)
    alternative = (
        cold_cadence.forecast(host, site["home"], site["map"], context) if primary else None
    )
    if (
        capture["primary"] != primary
        or capture["challenger"] != alternative
        or attempts[-1]["estimate"] != (primary["estimate"] if primary else None)
        or attempts[-1]["reason"] != (None if primary else "insufficient-structure")
    ):
        raise ValueError("Changed prediction pair")


def locks(cache: Path | None = None):
    held = {}
    peers = cold_reference.peers("unseen.example")
    for batch, expected in BATCHES.items():
        path = STUDIES / f"cold-lock-{batch}.json"
        if sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Public lock changed")
        inputs = load_snapshot(path)
        cases = inputs.pop("sites")
        if not cases or inputs != dict(
            month=MONTH,
            primary="v37-structure",
            challenger="v38-cadence",
            calibration=cold_reference.DIGEST,
            inputs=cold_cadence.DIGEST,
        ):
            raise ValueError("Unexpected model or period")
        for host, row in cases.items():
            key = host.removeprefix("www.")
            if key in held or cold_reference.peers(host).keys() != peers.keys():
                raise ValueError("Duplicate or related domain")
            verify_capture(host, row, cache, legacy_filing=True)
            held[key] = (host, row)
    return dict(held.values())


def compare(baseline, candidate):
    """Count each eligible domain once, whether or not it received a point."""
    if len(baseline) != len(candidate):
        raise ValueError("Different opportunities")
    outcomes = {}
    for label, rows in (("primary", baseline), ("challenger", candidate)):
        large = sum(
            max(r["estimate"], r["actual"]) >= 5 * min(r["estimate"], r["actual"])
            for r in rows
            if r["estimate"] is not None
        )
        outcomes[label] = dict(**cold_replay.groups(rows), largeErrors=large)
    for a, b in zip(baseline, candidate, strict=True):
        if any(a[k] != b[k] for k in ("host", "actual", "filing")) or (a["estimate"] is None) != (
            b["estimate"] is None
        ):
            raise ValueError("Mismatched scope, label or coverage")
    return outcomes


def reconcile_publisher(data, locked):
    """Keep the site's unfiltered project report separate from exact-host results."""
    report, scope = data["report"], data["coverage"]
    host = report["host"]
    if (
        host not in locked
        or report["month"] != MONTH
        or report["providerTimeZone"] is not None
        or report["predictionCommit"] != "f37fd619987d847744d688c20d984cd859bff44b"
        or (scope["host"], scope["icp"]) != (host, report["icp"])
        or not locked[host]["site"]["icp"]
    ):
        raise ValueError("Publisher, scope or forecast does not match")

    series = report["daily"]
    days = month_dates(MONTH)
    if (
        sorted(series) != days
        or any(type(pv) is not int or pv <= 0 for pv in series.values())
        or type(report["pageviews"]) is not int
        or sum(series.values()) != report["pageviews"]
        or report["zeroDays"] != []
        or report["annualStamp"] != days[0] + " 00:00:00"
        or report["quarterStamps"] != [d + " 00:00:00" for d in days]
        or report["dailyProjectionSha256"] != digest(dict(host=host, month=MONTH, daily=series))
    ):
        raise ValueError("Incomplete or mismatched monthly and daily series")
    after_lock = datetime(2026, 12, 27, 18, 1, 31, tzinfo=UTC)
    for key in ("yearly", "quarterly"):
        receipt = report["sourceResponses"][key]
        if (
            len(bytes.fromhex(receipt["sha256"])) != 32
            or datetime.fromisoformat(receipt["retrievedUTC"]) <= after_lock
        ):
            raise ValueError("Unverified or premature chart request")
    pages = scope["sampledPages"]
    maps = scope["sitemaps"]
    urls = {r["url"] for r in pages}
    if (
        len(urls) != scope["checkedTemplates"]
        or len(urls) != len(pages)
        or report["reference"] not in urls
        or not all(p["html"] and p["sameCollector"] for p in pages)
        or scope["matchedTemplates"] != len(pages)
        or any(not q["url"].startswith(f"https://{host}/") for q in pages + maps)
        or maps[0]["element"] != "sitemapindex"
        or maps[0]["entries"] != len(maps) - 1
        or not all(r["element"] == "urlset" and r["sameHost"] for r in maps[1:])
        or sum(r["entries"] for r in maps[1:]) != scope["sitemapEntries"]
        or scope["uniqueUrls"] != scope["sitemapEntries"]
    ):
        raise ValueError("Missing or conflicting installation evidence")

    return dict(
        scope="publisher-property",
        timeZone=None,
        sampled=len(pages),
        **{
            key: cold_replay.observation(host, True, report["pageviews"], locked[host][key])
            for key in ("primary", "challenger")
        },
    )


def publisher():
    path = STUDIES / "cold-publisher-01.json"
    if sha256(path.read_bytes()).hexdigest() != (
        "a67315179153fa57a54d30148556cf3e6c7badf0f2e82d912ebdb032213bb1c4"
    ):
        raise ValueError("Published evidence has changed")
    return reconcile_publisher(load_snapshot(path), locks())


def replay():
    table = cold_cadence.contexts()
    cases = {host: fields for host, *fields in cold_replay.previous_sites()}
    baseline = cold_replay.replay()
    if cases.keys() != table.keys() or baseline != load(cold_replay.RESULTS):
        raise ValueError("Unexpected historical scope")
    reports = {}
    rows = {}
    for panel, before in baseline["rows"].items():
        after = []
        for old in before:
            host = old["host"]
            source, home, snapshot, filing, actual = cases[host]
            cold_cadence.check(table[host], home)
            prediction = None
            if old["estimate"] is not None:
                # Availability is fixed by V37 structural support, before errors.
                exclude = {
                    h for h, data in cases.items() if panel == "source" and data[0] == source
                }
                prediction = cold_cadence.forecast(
                    host, home, snapshot, table[host], exclude=exclude
                )
            after.append(cold_replay.observation(host, filing, actual, prediction))
        reports[panel] = compare(before, after)
        rows[panel] = after

    for key in ("site", "source"):
        # One result per host. Never combine both views of the development panel.
        reports[key + "WithTransfer"] = compare(
            baseline["rows"][key] + baseline["rows"]["transfer"], rows[key] + rows["transfer"]
        )
    return dict(month=MONTH, historical=reports, challengerRows=rows, publisher=publisher())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--cache", type=Path, help="Optional local public document cache")
    args = parser.parse_args()
    held = locks(args.cache)
    result = replay()
    if args.write:
        write_json(RESULTS, result)
    elif result != load(RESULTS):
        parser.error("The historical comparison has changed")
    for k, row in result["historical"].items():
        print(
            k,
            [
                (s["all"]["hits"], s["all"].get("median"), s["all"].get("p90"), s["largeErrors"])
                for s in row.values()
            ],
        )
    print(
        "Unseen URLs:",
        len(held),
        "First attempts:",
        sum(r["history"][0]["estimate"] is not None for r in held.values()),
    )
