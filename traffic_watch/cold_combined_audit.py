"""Verify three subsequent public leads without changing the V42 paired study."""

import argparse
import json
from datetime import date
from pathlib import Path

from .cold_directory import timestamp
from .cold_followup import pinned, replay_batch
from .cold_inventory_audit import replay_inventory
from .small_site import MONTH

DIGEST = "229b4cc9303cbfe5fc973d385654cb7da8c0ebd1a6324419324457f94fe21468"


def reconcile(host, report):
    """Two different publications must agree on hostname, period, timezone and PV."""
    earlier = report["firstSnapshot"]
    target = dict(month=MONTH, start=MONTH + "-01", end=MONTH + "-30", pageviews=1685)
    for item in (earlier, report):
        if (
            item["kind"] != "production"
            or item["status"] != "available"
            or item["hostnames"] != [host]
            or item["timezone"] != "America/La_Paz"
            or item["month"] != target
        ):
            raise ValueError("Wrong host, period or publisher timezone")
    days = earlier["days"]
    if (
        earlier["blob"] == report["blob"]
        or earlier["publicCommit"] == report["publicCommit"]
        or set(days) != {f"{MONTH}-{d:02}" for d in range(1, 31)}
        or not all(type(v) is int and v >= 0 for v in days.values())
        or sum(days.values()) != target["pageviews"]
    ):
        raise ValueError("Distinct monthly archive and complete daily series required")
    return target["pageviews"]


def review(audit, cache=None):
    """A public foreign report is a control even if the calendar is complete."""
    if audit["month"] != MONTH or set(audit["batches"]) != {"24", "25", "26"}:
        raise ValueError("Changed publisher leads")
    results = {}
    for n, info in audit["batches"].items():
        captures = replay_batch(n, info, cache)
        replay_inventory(n, info, captures, cache)
        (host,) = captures
        evidence = info["evidence"]
        if timestamp(evidence["observed"]) <= timestamp(info["published"]):
            raise ValueError("Review preceded forecast")
        first = captures[host]["history"][0]["estimate"]
        row = dict(first=first, excluded=info["exclusions"][host])
        if n == "24":
            days = evidence["days"]
            if len(days) != 21 or not all(
                date.fromisoformat(key).isoformat().startswith(MONTH + "-")
                and type(count) is int
                and count > 0
                for key, count in days.items()
            ):
                raise ValueError("Changed property observations")
            row.update(observedDays=len(days), partialSum=sum(days.values()))
        elif n == "25":
            if (
                evidence["days"]
                or evidence["end"] >= MONTH + "-01"
                or evidence["secondary"]["dailyRows"] != 0
            ):
                raise ValueError("Unexpected November rows")
        else:
            if first is not None or captures[host]["primary"] is not None:
                raise ValueError("A later site capture cannot replace the refusal")
            row.update(reportedPV=reconcile(host, evidence), timezone=evidence["timezone"])
        results[host] = row
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Directory of original site responses by hash")
    args = parser.parse_args()
    print(json.dumps(review(pinned("combined-audit", DIGEST), args.cache), indent=2))
