"""Replay the published issue-author rule using earlier cutoffs on fixed searches.

No GitHub requests. The old calendars are known and the website snapshots are
later than the outcomes. Filtering by date cannot recover a past search index.
"""

import argparse
import json
from collections import defaultdict
from datetime import date, timedelta
from statistics import mean

from . import (
    cold_activity_study,
    cold_calendar,
    cold_citations,
    cold_controls,
    cold_reference,
    cold_replay,
)
from .cold_followup import pinned
from .small_snapshot import load_snapshot

DIGEST = "96a6aef4bd4456a32c201687dc93960051d1873fd43c21ba06c4fa4eb4b62493"


def authors(record, extra_hosts):
    """Retain only aggregate counts and check the last month against V40."""
    months = cold_calendar.MONTHS
    cutoffs = [(date.fromisoformat(m + "-01") - timedelta(days=1)).isoformat() for m in months]
    if record["scanAt"] != "2026-12-27" or record["observedBeforeUTC"] != cutoffs:
        raise ValueError("Wrong issue cutoff")
    original = load_snapshot(cold_citations.ISSUES)["sites"]
    full = cold_citations.issue_authors()
    extra_hosts = set(extra_hosts)
    sample = record["sites"]
    # Earlier dates only remove results. An uncapped search returning zero
    # qualifying accounts still has zero for every earlier subset.
    needed = {h for h, (size, n) in original.items() if n or size == 100}
    if sample.keys() != needed | extra_hosts or full.keys() & extra_hosts:
        raise ValueError("Missing or overlapping issue history")
    counts = {h: dict.fromkeys(months, 0) for h in full.keys() - needed}
    for host, (size, series) in sample.items():
        for n in series:
            cold_citations.matches((size, n), 100)
        if len(series) != len(months) or series != sorted(series):
            raise ValueError("Invalid nested author counts")
        if host in original and [size, series[-1]] != original[host]:
            raise ValueError("Different November search snapshot")
        counts[host] = dict(zip(months, series, strict=True))
    return counts


def compare(rows, points, counts, sources, *, leave_source=False):
    """Apply the same eligibility and training exclusions to each paired estimate."""
    result = []
    for row in rows:
        host, month = row["host"], row["month"]
        exclude = set()
        if leave_source and host in sources:
            exclude = {h for h in sources if sources[h] == sources[host]}
        peers = cold_reference.peers(host, exclude=exclude)
        if not peers.keys() <= sources.keys() or peers.keys() & (exclude | {host}):
            raise ValueError("Unexpected peer pool")
        donors = [(p.response, counts[h][month]) for h, p in peers.items()]
        n = counts[host][month]
        base = points[host]
        adjusted = cold_citations.adjust(base, n, donors)
        # Compare on the displayed monthly integers. Both rules first produce
        # a 30-day point, then round to the target calendar length once.
        days = cold_calendar.DAYS[month]
        before = cold_calendar.scale(base, days)
        if not leave_source and row["V40"] != before:
            raise ValueError("Unmatched V40 estimate")
        result.append(
            dict(
                host=host,
                month=month,
                group=row["group"],
                filing=row["filing"],
                actual=row["actual"],
                authors=n,
                before=before,
                after=cold_calendar.scale(adjusted, days),
            )
        )
    return result


def summarize(rows):
    """Report host-weighted and month-weighted results on the same denominator."""
    if len({(r["host"], r["month"]) for r in rows}) != len(rows):
        raise ValueError("Repeated host and month")
    stats = {"changed": sum(r["before"] != r["after"] for r in rows)}
    for field in ("before", "after"):
        by_host = defaultdict(list)
        for row in rows:
            by_host[row["host"]].append(cold_calendar.hit(row[field], row["actual"]))
        balanced = mean(mean(seq) for seq in by_host.values()) if rows else None
        stats[field] = dict(
            **cold_citations.summary(rows, field),
            equalHostRate=round(balanced, 6) if balanced is not None else None,
        )
    return stats


def replay(*, include_rows=False):
    originals = cold_calendar.observed_rows()
    controls = cold_controls.observations()
    outside = {r["host"]: r["V40"] for r in controls if r["month"] == cold_calendar.BASE}
    if len(outside) != 9:
        raise ValueError("Missing control anchor month")
    counts = authors(pinned("issue-calendar", DIGEST), outside.keys())
    panels = load_snapshot(cold_replay.RESULTS)["rows"]
    published = load_snapshot(cold_activity_study.REPLAY)["rows"]
    sources = {r["host"]: r["source"] for r in panels["site"]}
    result = {}
    for split in ("site", "source", "controls"):
        if split == "controls":
            rows = compare(controls, outside, counts, sources)
        else:
            base = {r["host"]: r["estimate"] for r in published[split] + published["transfer"]}
            rows = compare(originals, base, counts, sources, leave_source=split == "source")
        report = {}
        for label, anchor in (("november", True), ("earlier", False)):
            group = [r for r in rows if (r["month"] == cold_calendar.BASE) == anchor]
            report[label] = {
                "all": summarize(group),
                "filing": summarize([r for r in group if r["filing"]]),
                "under1000": summarize([r for r in group if r["actual"] < 1000]),
            }
            if split != "controls":
                report[label]["transfer"] = summarize(
                    [r for r in group if r["group"] == "transfer"]
                )
        if include_rows:
            report["rows"] = rows
        result[split] = report
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", action="store_true", help="Include the paired calendar estimates")
    print(json.dumps(replay(include_rows=parser.parse_args().rows), allow_nan=False))
