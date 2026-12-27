"""Compare two frozen structure-only forecasts on identical opportunities."""

import argparse
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from . import cold_cadence, cold_reference, cold_replay, cold_start
from .io import write_json
from .signal_sources import STUDIES, load
from .sitemap_month import homepage
from .small_site import MONTH
from .small_snapshot import load_snapshot, validate_site

RESULTS = STUDIES / "cold-pairs.json"
BATCHES = {
    "01": "3565b455e11d790c2eaf477949602b864be011eb309bdcb68849b5b428e1fb3e",
}


def verify_capture(host, capture, cache=None):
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
    validate_site(host, site, cache)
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
    for batch, digest in BATCHES.items():
        path = STUDIES / f"cold-lock-{batch}.json"
        if sha256(path.read_bytes()).hexdigest() != digest:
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
            verify_capture(host, row, cache)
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
    return dict(month=MONTH, historical=reports, challengerRows=rows)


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
