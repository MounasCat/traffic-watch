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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache", type=Path, help="Check the original captured site files by SHA-256"
    )
    parser.add_argument(
        "--snapshot", type=Path, help="Check a saved copy of the linked visits.json"
    )
    args = parser.parse_args()
    print(json.dumps(review(args.cache, args.snapshot)))
