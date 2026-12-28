"""Replay post-release directory checks without contacting sites or analytics.

A reported monthly PV and its returned daily rows can agree even when some
dates are absent. Keep these host-level observations together and unscored.
"""

import argparse
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from .cn_months import period, reported_days
from .cold_followup import pinned, replay_batch
from .small_site import MONTH

DIGEST = "ba36069db4055656f2d73e9ac134cfa8a38f387e92fb34dd1360c29720396cc5"
RETRY = "16"


def timestamp(stamp):
    when = datetime.fromisoformat(stamp)
    if when.tzinfo is None:
        raise ValueError("Missing time zone")
    return when


def host_report(host, report, capture, first_review):
    """Check request scope and dates. Keep the total separate from the daily sum."""
    start, length = period(MONTH)
    end = start + timedelta(days=length)
    stats, daily = report["monthly"], report["daily"]
    query = dict(
        hostname=host,
        startAt=str(int(start.timestamp()) * 1000),
        endAt=str(int(end.timestamp()) * 1000 - 1),
    )
    if (
        report["homeSha256"] != capture["site"]["home"]["homeSha256"]
        or stats["query"] != query
        or daily["query"] != dict(query, unit="day", timezone="Asia/Shanghai")
        or not first_review <= timestamp(stats["at"]) < timestamp(daily["at"])
        or stats["sha256"] == daily["sha256"]
        or not all(re.fullmatch("[0-9a-f]{64}", r["sha256"]) for r in (stats, daily))
    ):
        raise ValueError("Unexpected public report origin, period or request order")
    total = report["pageviews"]
    if type(total) is not int or not isinstance(report["days"], dict):
        raise ValueError("Expected integer PV and dated observations")
    rows = [{"x": k, "y": v} for k, v in report["days"].items()]
    days = reported_days(MONTH, {"pageviews": total}, {"pageviews": rows})
    if len(days) == length or not all(days.values()):
        raise ValueError("Expected a sparse series of positive bins")
    primary = capture["primary"]["estimate"]
    return dict(
        primary=primary,
        recordedPV=total,
        observedDates=len(days),
        absentDates=length - len(days),
        factor=round(max(primary / total, total / primary), 4),
    )


def review(evidence, cache=None):
    """Verify the first decision for every host and label any repeat separately."""
    batches = evidence["batches"]
    observed = {h: timestamp(t) for h, t in evidence["firstReview"].items()}
    if evidence["month"] != MONTH or set(batches) != {str(i) for i in range(14, 21)}:
        raise ValueError("Unexpected study or calendar")
    first, repeats, unblinded = {}, {}, []
    for batch in sorted(batches):
        info = batches[batch]
        published = timestamp(info["published"])
        if not re.fullmatch("[0-9a-f]{40}", info["commit"]):
            raise ValueError("Invalid lock reference")
        for host, capture in replay_batch(batch, info, cache).items():
            if batch == RETRY:
                if host not in first or first[host]["primary"] or not capture["primary"]:
                    raise ValueError("Only initial abstentions can be retried")
                repeats[host] = capture
                if observed[host] <= published:
                    unblinded.append(host)
                continue
            if host in first or host not in observed or observed[host] <= published:
                raise ValueError("Duplicate or already reviewed host")
            first[host] = capture
    abstained = {h for h, r in first.items() if r["primary"] is None}
    if (
        first.keys() != observed.keys()
        or repeats.keys() != abstained
        or unblinded != ["www.gnix807.cn"]
    ):
        raise ValueError("Changed review or retry history")

    reports = evidence["reports"]
    registered = evidence["relatedProperty"]
    if (
        registered not in batches["19"]["exclusions"]
        or reports.keys() != batches["19"]["exclusions"].keys() | batches["20"]["exclusions"].keys()
        or timestamp(reports[registered]["daily"]["at"]) >= timestamp(batches["20"]["published"])
    ):
        raise ValueError("Related host was selected after the first outcome")
    related = next(iter(batches["20"]["exclusions"]))
    if timestamp(reports[registered]["daily"]["at"]) >= timestamp(
        first[related]["history"][0]["at"]
    ):
        raise ValueError("Changed order of related homepage acquisition")
    results = {}
    for host, report in reports.items():
        if host not in batches[report["batch"]]["exclusions"]:
            raise ValueError("Report detached from its lock")
        results[host] = host_report(host, report, first[host], observed[host])
    return dict(
        hosts=len(first),
        estimates=len(first) - len(abstained),
        filingHints=sum(bool(r["site"] and r["site"]["icp"]) for r in first.values()),
        recovered={h: row["primary"]["estimate"] for h, row in repeats.items()},
        unblindedRetries=unblinded,
        publicProperty=registered,
        breakdowns=results,
        eligibleOwnerReports=0,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Optional local cache of public HTML and maps")
    result = review(pinned("directory", DIGEST), parser.parse_args().cache)
    print(json.dumps(result, indent=2))
