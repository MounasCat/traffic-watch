"""Replay the frozen PGSTY GA4 transfer study without fetching pages or fitting on PGSTY.

The protocol scores one latest month per host. Reusing the same structural forecast
over older months is an additional sensitivity check, with repeated sites.
"""

import argparse
import json
from calendar import monthrange
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path

from . import pgsty_months, small_capacity, small_links, small_replay, small_v36
from .cn_verified import point_metrics
from .io import write_json
from .signal_sources import STUDIES, load
from .sitemap_month import forecast, training
from .small_blind import prior_signals
from .small_lock import freeze
from .small_site import AS_OF, validate_home

LOCK = STUDIES / "small-lock-ga-03.json"
RESULTS = STUDIES / "pgsty-results.json"
PROTOCOL = "c80a9f549c11d04959de1c9a8bf1efddace51091"
COMMIT = "e1d9ed4fc9f0ae6acfda9e5663a6e1fae2a9f1f5"
LOCK_SHA = "1ea9e26134381ce37297f3351f38ef12f9e8bbe5245701958a0988ae6455a091"
REFERENCE_DAYS = 30
DESIGNS = ("v33", "v34", "v36", "capacity", "links")


def scaled(row, days):
    """Always scale the original 30-day integer point, avoiding a second rounding."""
    return {
        key: round(row[key]["estimate"] * days / REFERENCE_DAYS) if row[key] else None
        for key in DESIGNS
    }


def _from_features(rows):
    """Recompute all five designs from the published, label-free page aggregates."""
    ranked = prior_signals()
    old = training(load(STUDIES / "cn-months.json")["sites"], ranked, structured=True)
    _, _, v34 = small_replay.calibration()
    _, _, v36 = small_v36.panel()
    _, _, revised = small_capacity.panel()
    _, _, links = small_links.panel()
    known = {h.removeprefix("www.") for pool in (old, v34, v36, revised, links) for h in pool}
    if any(host.removeprefix("www.") in known for host in rows):
        raise ValueError("Publisher site overlaps training")
    sizes = [s["pages"] for s, _ in old.values()]
    output = {}
    for host, frozen in rows.items():
        home, snapshot = frozen["home"], frozen["map"]
        validate_home(home, home["homeSha256"], snapshot)
        row = dict.fromkeys(DESIGNS)
        row.update(
            home=home, map=snapshot, mix=frozen["mix"], ranked=host.removeprefix("www.") in ranked
        )
        # V33 only estimates within the range of page counts in its reference pool.
        if snapshot and min(sizes) <= snapshot["pages"] <= max(sizes):
            row["v33"] = forecast(old, host, snapshot)
        if snapshot or (home["links"] and (home["archive"] or home["datedDays"])):
            row["v34"] = small_replay.predict(host, home, snapshot, v34)
            row["v36"] = small_v36.predict(host, home, snapshot, v36)
            row["capacity"] = small_capacity.predict(host, home, snapshot, revised)
            row["links"] = small_v36.predict(
                host, dict(home, mix=frozen["mix"]), snapshot, links, rule=small_links.features
            )
        output[host] = row
    return output


def _from_pages(rows, cache):
    """Re-extract every input covered by the lock from SHA-256-named local originals."""
    sites = {}
    for host, row in rows.items():
        ref = {"url": f"https://{host}/", "sha256": row["home"]["homeSha256"]}
        sites[host] = {"source": {host: [ref]}, "map": row["map"]}
    return freeze({"sites": sites}, cache, revised=True, links=True)["sites"]


def replay(cache=None):
    """Check the public lock and reproduce estimates before reading any target outcome."""
    raw = LOCK.read_bytes()
    if sha256(raw).hexdigest() != LOCK_SHA:
        raise ValueError("Changed PGSTY forecast lock")
    lock = json.loads(raw)
    if (
        lock["protocol"] != PROTOCOL
        or lock["asOf"] != AS_OF.isoformat()
        or lock["referenceDays"] != REFERENCE_DAYS
        or lock["publisher"] != "pgsty"
        or lock["source"]
        != f"https://github.com/pgsty/pgsty.com/tree/{pgsty_months.REVISION}/docs/impact-evidence"
    ):
        raise ValueError("Changed protocol, source or feature cutoff")
    rows = lock["sites"]
    usable = {host: row for host, row in rows.items() if row["home"] is not None}
    predicted = _from_features(usable) if cache is None else _from_pages(usable, cache)
    if predicted.keys() != usable.keys():
        raise ValueError("Missing or unexpected PGSTY homepage")
    fields = (*DESIGNS, "home", "map", "mix", "ranked")
    for host, row in rows.items():
        expected = predicted.get(host, dict.fromkeys(fields))
        if {k: row[k] for k in fields} != expected or row["scaled"] != scaled(row, row["days"]):
            raise ValueError(f"PGSTY forecast mismatch for {host}")
    return rows


def observations(locked, sites):
    """Join only exact host/month totals. No prior is allowed across a gap."""
    if sites.keys() != locked.keys():
        raise ValueError("Publisher hostname inventory differs from the lock")
    rows = []
    for host, site in sorted(sites.items()):
        ref, months = locked[host], site["months"]
        if ref["period"] != max(months) or ref["streams"] != site["streams"]:
            raise ValueError("Changed target month or stream count")
        for month, values in sorted(months.items()):
            first = date.fromisoformat(month + "-01")
            days = monthrange(first.year, first.month)[1]
            latest = month == ref["period"]
            if days != values["days"] or (latest and days != ref["days"]):
                raise ValueError("Incomplete or mismatched calendar month")
            before = (first - timedelta(days=1)).isoformat()[:7]
            prior = months.get(before)
            rows.append(
                dict(
                    host=host,
                    month=month,
                    latest=latest,
                    days=days,
                    streams=site["streams"],
                    filing=ref["filing"],
                    actual=values["pageviews"],
                    **scaled(ref, days),
                    previous=round(prior["pageviews"] * days / prior["days"]) if prior else None,
                )
            )
    return rows


def metrics(rows, field):
    """Preserve eligibility and coverage even if a zero prevents a multiplicative score."""
    available = [row for row in rows if row[field] is not None]
    if any(type(r["actual"]) is not int or r["actual"] < 0 for r in rows) or any(
        type(r[field]) is not int or r[field] < 0 for r in available
    ):
        raise ValueError("Expected nonnegative integer counts")
    positive = [row for row in available if row["actual"] > 0 and row[field] > 0]
    result = point_metrics(positive, field)
    result.update(
        eligible=len(rows), available=len(available), abstained=len(rows) - len(available)
    )
    return result


def summarize(rows):
    def compare(subset, fields=(*DESIGNS, "previous")):
        return {key: metrics(subset, key) for key in fields}

    paired = [r for r in rows if r["v36"] is not None and r["previous"] is not None]
    return dict(
        all=compare(rows),
        singleStream=compare([r for r in rows if r["streams"] == 1]),
        multiStream=compare([r for r in rows if r["streams"] > 1]),
        filing=compare([r for r in rows if r["filing"]]),
        paired=compare(paired, ("v36", "capacity", "links", "previous")),
    )


def build(cache=None):
    locked = replay(cache)
    rows = observations(locked, pgsty_months.load_months())
    latest = [r for r in rows if r["latest"]]
    abstentions = {
        h: "no-usable-homepage" if not r["home"] else "no-map-date-or-archive"
        for h, r in locked.items()
        if r["v36"] is None
    }
    source = pgsty_months.metadata()
    return dict(
        publisher=source["publisher"],
        metric=source["metric"],
        scope=source["scope"],
        source=source["source"]["archive"],
        license=source["license"],
        licenseUrl=source["licenseUrl"],
        protocol=PROTOCOL,
        commit=COMMIT,
        lockSha256=LOCK_SHA,
        referenceDays=REFERENCE_DAYS,
        latest=latest,
        abstentions=abstentions,
        zeros=[r for r in rows if any(r[k] == 0 for k in ("actual", "previous", *DESIGNS))],
        checks=dict(latest=summarize(latest), allMonthsSensitivity=summarize(rows)),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache", type=Path, help="Rebuild from local homepage and sitemap originals"
    )
    parser.add_argument("--check", action="store_true", help="Compare with the published replay")
    args = parser.parse_args()
    report = build(args.cache)
    if args.check:
        if report != load(RESULTS):
            parser.error("Outdated PGSTY transfer report")
    else:
        write_json(RESULTS, report)
    print(report["checks"]["latest"]["all"])


if __name__ == "__main__":
    main()
