"""Recheck the V37 reference on already known outcomes and replay prediction locks.

Never pass the label or source group into the feature rule. Refuse missing
entries, duplicated domains and a silently changed set of comparison hosts.
"""

import argparse
from collections import defaultdict
from datetime import UTC, datetime
from hashlib import sha256

from . import cn_followup, cn_second_lock, cold_reference, cold_start, small_capacity
from .cn_verified import point_metrics
from .counter_51 import reconcile
from .io import write_json
from .signal_sources import STUDIES, load
from .small_public import display
from .small_site import MONTH
from .small_snapshot import load_snapshot, validate_site

RESULTS = STUDIES / "cold-replay.json"
LOCKS = {
    "journals-01": "f557b2ba7784af8f83684bccc73ad9f536804bd042d8dc4f28f90e3a833ae1a3",
}


def verify_lock(batch, cache=None):
    path = STUDIES / f"cold-{batch}.json"
    if sha256(path.read_bytes()).hexdigest() != LOCKS[batch]:
        raise ValueError("Prediction lock has changed")
    data = load_snapshot(path)
    sites = data.pop("sites")
    if not sites or data != dict(
        version=cold_start.VERSION,
        method="structure-only",
        month=MONTH,
        calibration=cold_reference.DIGEST,
    ):
        raise ValueError("Unexpected period or reference")
    for host, record in sites.items():
        if set(record) == {"ranked", "reason", "capturedAt", "prediction"}:
            if record["prediction"] is not None or record["reason"] != "unavailable":
                raise ValueError("Missing observations for a claimed estimate")
            continue
        if set(record) != {"site", "via", "ranked", "prediction", "reason"}:
            raise ValueError("Unexpected evaluation fields")
        site = record["site"]
        validate_site(host, site, cache)
        if record["via"] and cache:
            via = record["via"]
            raw = (cache / via["rootSha256"]).read_bytes()
            if (
                sha256(raw).hexdigest() != via["rootSha256"]
                or cold_start.landing(host, raw) != via["url"]
            ):
                raise ValueError("Different original landing page")
        point = cold_start.forecast(host, site)
        reason = "insufficient-structure" if point is None else None
        if point != record["prediction"] or record["reason"] != reason:
            raise ValueError("Frozen forecast mismatch")
    return sites


def observation(host, filing, truth, result):
    if type(truth) is not int or truth <= 0:
        raise ValueError("Require positive integer monthly pageviews")
    return dict(
        host=host,
        filing=bool(filing),
        actual=truth,
        estimate=result["estimate"] if result else None,
        low=result["low"] if result else None,
        high=result["high"] if result else None,
    )


def summary(rows):
    """A failed estimate adds one eligible opportunity and no hit."""
    if len({r["host"].removeprefix("www.") for r in rows}) != len(rows):
        raise ValueError("Duplicate comparison host")
    for row in rows:
        if type(row["actual"]) is not int or row["actual"] <= 0:
            raise ValueError("Invalid outcome")
        if row["estimate"] is not None:
            values = [row[k] for k in ("low", "estimate", "high")]
            if any(type(x) is not int or x <= 0 for x in values) or values != sorted(values):
                raise ValueError("Invalid prediction or interval")
    return dict(
        **point_metrics(rows, "estimate"),
        inInterval=sum(
            row["low"] <= row["actual"] <= row["high"]
            for row in rows
            if row["estimate"] is not None
        ),
    )


def groups(rows):
    return dict(
        all=summary(rows),
        filing=summary([r for r in rows if r["filing"]]),
        under1000=summary([r for r in rows if r["actual"] < 1000]),
    )


def previous_sites():
    """Use the first inclusion batch to hold out entire sources of development data."""
    homes, sites, _ = small_capacity.panel()
    peers = cold_reference.peers("unseen.example")
    sources = {}
    for name in ("cn-months", "cn-external", "cn-extra-months", "cn-verified", "cn-followup"):
        for host in load(STUDIES / f"{name}.json")["sites"]:
            sources.setdefault(host, name)
    for host, peer in peers.items():
        site = sites[host]
        if set(site["source"]) != {host} or site["months"][MONTH]["pageviews"] != peer.actual:
            raise ValueError("Calibration period or scope mismatch")
        yield host, sources[host], homes[host], site.get("map"), site.get("filing"), peer.actual
    locked = cn_followup.forecasts(cn_second_lock.LOCKS)
    observed = load(cn_second_lock.INPUT)["sites"]
    for row in load(cn_second_lock.RESULTS)["rows"]:
        if row["month"] != MONTH or row["cohort"] != "primary":
            continue
        host = row["host"]
        source = observed[host]
        if set(source["source"]) != {host} or host in peers:
            raise ValueError("Unexpected overlap or scope")
        if row["actual"] != source["months"][MONTH]["pageviews"]:
            raise ValueError("Different transfer label")
        yield (
            host,
            "transfer",
            locked[host]["home"],
            locked[host]["map"],
            source["filing"],
            row["actual"],
        )


def journal_pilot():
    """A separate, related publisher with no independently established day boundary."""
    path = STUDIES / "cold-journal-observations.json"
    if sha256(path.read_bytes()).hexdigest() != (
        "bf303de346e32cecb85365f4bf4be5c1bb066f9ed01f774171620ade0fb3cf34"
    ):
        raise ValueError("Changed journal evidence")
    data = load_snapshot(path)
    commit = "aa17d9357a288fd8cb525d89e69bac136ed326f7"
    locked_at = datetime.fromisoformat("2026-12-27T17:43:44Z")
    locked = verify_lock("journals-01")
    if (
        data["predictionCommit"] != commit
        or data["reportTimeZone"] is not None
        or sorted(s["host"] for s in data["sites"]) != sorted(locked)
    ):
        raise ValueError("Different journal pilot, timezone or prediction lock")
    rows = []
    for site in data["sites"]:
        host = site["host"]
        record = locked[host]
        start, end = (datetime.fromisoformat(site[k]) for k in ("startedUTC", "retrievedUTC"))
        if (
            site["month"] != MONTH
            or not site["icp"].startswith(data["publisherCluster"] + "-")
            or not record["site"]["icp"]
            or not start.tzinfo == end.tzinfo == UTC
            or not datetime.fromisoformat(record["site"]["capturedAt"]) <= locked_at < start <= end
            or site["reference"] != record["via"]["url"]
            or len({p["path"] for p in site["templateSamples"]}) < 4
        ):
            raise ValueError("Inconsistent journal provenance")
        checks = reconcile(site)
        if checks["zeroDays"] or any(
            site[k] != checks[k] for k in ("dailyProjectionSha256", "zeroDays", "projectZeroDays")
        ):
            raise ValueError("Incomplete or different journal series")
        rows.append(observation(host, True, checks["hostPageviews"], record["prediction"]))
    return dict(publishers=1, timeZone=None, score=summary(rows), rows=rows)


def replay():
    if cold_reference.build() != cold_reference.TABLE.read_bytes():
        raise ValueError("Reference has changed")
    cases = list(previous_sites())
    batches = defaultdict(set)
    for host, source, *_ in cases:
        batches[source].add(host)
    if len(cases) != 45 or len(batches["transfer"]) != 9:
        raise ValueError("Historical scope changed")
    panels = {"site": [], "source": [], "transfer": []}
    for host, source, home, snapshot, filing, pv in cases:
        for panel in ["transfer"] if source == "transfer" else ["site", "source"]:
            exclude = batches[source] if panel == "source" else ()
            pool = cold_reference.peers(host, exclude=exclude)
            landing, _ = small_capacity.features(home, snapshot)
            # The CLI cannot return a band with fewer than four comparable
            # peers. Apply the same availability gate to the old archives.
            result = None
            usable = snapshot or (home["links"] and (home["datedDays"] or home["archive"]))
            if usable and sum(p.landing == landing for p in pool.values()) >= 4:
                result = display(host, home, snapshot, pool)
            panels[panel].append(dict(source=source, **observation(host, filing, pv, result)))
    return dict(
        month=MONTH,
        calibration=cold_reference.DIGEST,
        historical={panel: groups(rows) for panel, rows in panels.items()},
        rows=panels,
        journalPilot=journal_pilot(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for batch in LOCKS:
        print(batch, len(verify_lock(batch)))
    results = replay()
    if args.write:
        write_json(RESULTS, results)
    elif results != load(RESULTS):
        parser.error("Published replay differs")
    for panel, report in results["historical"].items():
        print(panel, report["all"])
