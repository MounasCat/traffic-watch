"""Verify public follow-up cases independently of the V40 release and owner trial.

The access notes describe what we observed in the field. Replay checks their
coverage and the underlying predictions without contacting any third party.
"""

import argparse
import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from . import (
    cold_activity,
    cold_activity_study,
    cold_cadence,
    cold_owners,
    cold_pairs,
    cold_reference,
)
from .signal_sources import STUDIES
from .small_site import MONTH
from .small_snapshot import load_snapshot

PUBLICATIONS = "b9d100665bcd8ba2cd1a86397f3ecaa34a5dc0718c9360fdb873325696527f07"
MANIFEST = "6c76bce151b320128b513ca662224ee2b1dad22b73c2ea9880ea7ae978fccf21"


def pinned(name, digest):
    path = STUDIES / f"cold-{name}.json"
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Changed follow-up evidence")
    return load_snapshot(path)


def replay_batch(batch, info, cache=None):
    if batch in cold_pairs.BATCHES:
        raise ValueError("Original study and follow-up overlap")
    inputs = pinned(f"lock-{batch}", info["capture"])
    sites = inputs.pop("sites")
    if inputs != dict(
        month=MONTH,
        primary="v37-structure",
        challenger="v38-cadence",
        calibration=cold_reference.DIGEST,
        inputs=cold_cadence.DIGEST,
    ):
        raise ValueError("Unexpected release or calendar")
    if sites.keys() != info["exclusions"].keys() or not all(info["exclusions"].values()):
        raise ValueError("Missing screening outcome")
    published = datetime.fromisoformat(info["published"])
    activity = {}
    for host, row in sites.items():
        cold_pairs.verify_capture(host, row, cache)
        if len(cold_reference.peers(host)) != 36:
            raise ValueError("Related training example")
        if datetime.fromisoformat(row["history"][-1]["at"]) > published:
            raise ValueError("Acquisition after publication")
        site = row["site"]
        point = None
        if row["primary"]:
            point = cold_activity.forecast(host, site["home"], site["map"], row["context"])
        activity[host] = dict(
            homeSha256=site["home"]["homeSha256"] if site else None, point=cold_owners.limits(point)
        )
    expected = cold_activity_study.manifest(captureSha256=info["capture"], sites=activity)
    if pinned(f"activity-{batch}", info["activity"]) != expected:
        raise ValueError("Activity points do not match captures")
    return sites


def compare_source(source, case):
    """Optional offline check against the publisher's pinned Cloudflare snapshot.

    Read only the public site's metadata and daily series. A rolling breakdown
    ending partway through a day cannot supply a calendar-month total.
    """
    if (
        source.get("hostname") != case["host"]
        or source.get("provider") != case["provider"]
        or source.get("updatedAt") != case["publishedThrough"]
        or source.get("startDate") != MONTH + "-01"
        or source.get("timeZone") != case["timezone"]
    ):
        raise ValueError("Different site, snapshot or calendar")
    rows = [r for r in source["daily"] if r["date"].startswith(MONTH + "-")]
    if [r["date"] for r in rows] != [f"{MONTH}-{i:02}" for i in range(1, 31)]:
        raise ValueError("Incomplete or repeated day")
    values = [r["pageViews"] for r in rows]
    if values != case["daily"] or any(type(x) is not int for x in values):
        raise ValueError("Changed daily counts")


def review(cache=None, source=None):
    evidence = pinned("followup", MANIFEST)
    batches = evidence["batches"]
    hosts = {}
    for batch, info in batches.items():
        rows = replay_batch(batch, info, cache)
        if hosts.keys() & rows.keys():
            raise ValueError("Repeated host")
        hosts.update(rows)
    case = evidence["secondary"]
    days = case["daily"]
    if (
        case["host"] not in batches["08"]["exclusions"]
        or datetime.fromisoformat(case["checked"])
        <= datetime.fromisoformat(batches["08"]["published"])
        or case["month"] != MONTH
        or case["timezone"] != "Asia/Shanghai"
        or len(days) != 30
        or any(type(n) is not int or n < 0 for n in days)
        or sum(days) != case["sum"]
        or days.count(0) != case["zeroDays"]
        or case["independentMonthlyTotal"] is not None
    ):
        raise ValueError("Inconsistent secondary case")
    if source is not None:
        compare_source(load_snapshot(source), case)
    return dict(
        publicLeads=len(hosts),
        estimates=sum(r["primary"] is not None for r in hosts.values()),
        homepageFilings=sum(bool(r["site"] and r["site"]["icp"]) for r in hosts.values()),
        secondaryDaySum=case["sum"],
        zeroDays=case["zeroDays"],
        eligible=0,
    )


def verify_record(record, previous, cache):
    """Check the audit trail, optionally against locally held original bytes."""
    time = datetime.fromisoformat(record["checked"])
    if time <= previous:
        raise ValueError("Report observed before its freeze or source page")
    if cache is not None:
        digest = record["sha256"]
        if sha256((cache / digest).read_bytes()).hexdigest() != digest:
            raise ValueError("Changed publication snapshot")
    return time


def compare_chart(chart, response):
    """Check calendar labels before reading a value. Never shift the year."""
    months = [
        datetime.strptime(label, "%Y年%m月").strftime("%Y-%m")
        for label in response["yearMonthList"]
    ]
    if months != chart["months"] or len(months) != len(set(months)):
        raise ValueError("Different or repeated chart month")
    if MONTH in months:
        values = response["visitCountByMonthList"]
        if (
            len(values) != len(months)
            or values[months.index(MONTH)] != chart["november2026"]["value"]
        ):
            raise ValueError("Visit count does not match calendar")


def publications(cache=None):
    """Replay batches 12–13 separately from the owner study and earlier cases."""
    data = pinned("publications", PUBLICATIONS)
    records = data["records"]
    seen = {}
    for batch, info in data["batches"].items():
        sites = replay_batch(batch, info, cache)
        if seen.keys() & sites.keys():
            raise ValueError("Repeated host")
        seen.update(sites)
        for host in sites:
            entry = records[host]
            if not entry["url"].startswith(f"https://{host}/"):
                raise ValueError("Different publisher")
            checked = verify_record(entry, datetime.fromisoformat(info["published"]), cache)
            if "chart" not in entry:
                continue
            script_time = verify_record(entry["script"], checked, cache)
            chart = entry["chart"]
            verify_record(chart, script_time, cache)
            # A website visit count is not a pageview count. Retain its label
            # and calendar for audit without turning it into a target value.
            if chart["metric"] != "网站访问量" or (MONTH in chart["months"]) != (
                "november2026" in chart
            ):
                raise ValueError("Incorrect label or calendar")
            if cache is not None:
                compare_chart(chart, load_snapshot(cache / chart["sha256"]))
    if seen.keys() != records.keys():
        raise ValueError("Unexpected publication")
    return dict(
        publicLeads=len(seen),
        estimates=sum(r["primary"] is not None for r in seen.values()),
        homepageFilings=sum(bool(r["site"] and r["site"]["icp"]) for r in seen.values()),
        charts=sum("chart" in r for r in records.values()),
        targetMonthCharts=sum(
            MONTH in r.get("chart", {}).get("months", ()) for r in records.values()
        ),
        eligible=0,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache", type=Path, help="Check the original captured site files by SHA-256"
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--publications",
        action="store_true",
        help="Replay publisher posts and portal charts (batches 12 and 13)",
    )
    group.add_argument("--snapshot", type=Path, help="Check a saved copy of the linked visits.json")
    args = parser.parse_args()
    result = publications(args.cache) if args.publications else review(args.cache, args.snapshot)
    print(json.dumps(result))
