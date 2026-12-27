"""Verify root-only predictions without fetching a report or a target website."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path

from . import cold_cadence, cold_owners, cold_reference, cold_start
from .counter_51 import digest, month_dates
from .signal_sources import STUDIES
from .small_site import MONTH, home_signals
from .small_snapshot import load_snapshot

LOCK = STUDIES / "cold-cn-home-01.json"
LOCK_SHA = "b16230173591b44854d8697a99a0ef286d294445819d71fb3066bfcf1b0f3047"
OCTOBER = STUDIES / "cold-publisher-october.json"
OCTOBER_SHA = "8a7fc4e49cdcf14afec1d55577d87df13e661bc9f6e6b8ab68efc2b3d95dc215"


def check_home(host, row, cache=None):
    """A filing is an eligibility clue. Its value never enters either formula."""
    if set(row) != {
        "home",
        "context",
        "filing",
        "capturedAt",
        "linkHint",
        "flags",
        "primary",
        "challenger",
    }:
        raise ValueError("Unexpected field in a homepage forecast")
    home = row["home"]
    if not isinstance(row["context"], dict) or "homeSha256" in row["context"]:
        raise ValueError("Ambiguous homepage identity")
    site = dict(
        url=f"https://{host}/", capturedAt=row["capturedAt"], icp=False, home=home, map=None
    )
    primary = cold_start.forecast(host, site)
    context = {**row["context"], "homeSha256": home["homeSha256"]}
    cold_cadence.check(context, home)
    challenger = cold_cadence.forecast(host, home, None, context) if primary else None
    if row["primary"] != cold_owners.limits(primary) or row["challenger"] != cold_owners.limits(
        challenger
    ):
        raise ValueError("Changed prediction or abstention")
    if cache:
        # Optional independent replay of the public aggregates. The raw
        # documents are intentionally not redistributed in the release.
        path = cache / home["homeSha256"]
        if not path.is_file() or path.is_symlink() or path.stat().st_size > 4_000_000:
            raise ValueError("Missing or invalid homepage capture")
        raw = path.read_bytes()
        if home_signals(raw, host) != home or cold_cadence.evidence(raw, host) != context:
            raise ValueError("Homepage differs from the pre-registered input")
    return cold_start.basis(primary)


def verify(cache: Path | None = None):
    if sha256(LOCK.read_bytes()).hexdigest() != LOCK_SHA:
        raise ValueError("Homepage prediction lock changed")
    batch = load_snapshot(LOCK)
    rows = batch.pop("sites")
    if len(rows) != 85 or batch != {
        "month": MONTH,
        "primary": "v37-structure",
        "challenger": "v38-cadence",
        "surface": "https-root-only",
        "calibration": cold_reference.DIGEST,
        "inputs": cold_cadence.DIGEST,
    }:
        raise ValueError("Unexpected prediction cohort")
    previous = set(load_snapshot(cold_owners.INPUT)["sites"])
    previous.update(load_snapshot(STUDIES / "cold-lock-01.json")["sites"])
    prior_groups = {cold_reference.boundary(h) for h in previous}
    groups = Counter(cold_reference.boundary(h) for h in rows)
    if prior_groups & groups.keys() or len(groups) != 84:
        raise ValueError("Unexpected publisher overlap")
    # This is a dated search receipt. Later observations belong in a new file.
    review = load_snapshot(STUDIES / "cold-cn-review-01.json")
    if (
        review["predictionCommit"] != "4119240dbc0abb0d15d8c4b430e9c51c0b53b167"
        or review["lockSha256"] != LOCK_SHA
        or review["hosts"] != len(rows)
        or review["month"] != MONTH
        or review["verifiedReports"] != 0
        or sum(review["counts"].values()) != len(rows)
        or review["homepageHints"] != sum(row["linkHint"] for row in rows.values())
        or review["counts"]["no-chart-link-on-homepage"] != len(rows) - review["homepageHints"]
    ):
        raise ValueError("Mismatched first-pass report inventory")
    support = Counter()
    for host, row in rows.items():
        related = groups[cold_reference.boundary(host)] > 1
        if ("shared-publisher" in row["flags"]) != related or len(cold_reference.peers(host)) != 36:
            raise ValueError("Review the related domains before counting these cases")
        support[check_home(host, row, cache)] += 1
    return dict(
        hosts=len(rows),
        groups=len(groups),
        basis=dict(support),
        linkHints=sum(r["linkHint"] for r in rows.values()),
        weakFilings=sum("filing-review" in r["flags"] for r in rows.values()),
    )


def check_earlier_month(older, reference):
    """Validate a second chart month without creating another blind site."""
    days = month_dates("2026-10")
    daily = older["daily"]
    if (
        older["month"] != "2026-10"
        or reference["month"] != MONTH
        or any(
            older[key] != reference[key]
            for key in ("host", "reference", "sourceId", "sourceResponses")
        )
        or older["independentHost"] is not False
        or older["providerTimeZone"] is not None
        or sorted(daily) != days
        or any(type(n) is not int or n <= 0 for n in daily.values())
        or type(older["pageviews"]) is not int
        or sum(daily.values()) != older["pageviews"]
        or older["annualStamp"] != days[0] + " 00:00:00"
        or older["quarterStamps"] != [d + " 00:00:00" for d in days]
        or older["dailyProjectionSha256"]
        != digest(dict(host=older["host"], month=older["month"], daily=daily))
    ):
        raise ValueError("Unexpected chart month, scope or daily series")
    return {"month": older["month"], "days": len(daily), "publisherPV": older["pageviews"]}


def october():
    if sha256(OCTOBER.read_bytes()).hexdigest() != OCTOBER_SHA:
        raise ValueError("Changed retrospective check")
    return check_earlier_month(
        load_snapshot(OCTOBER), load_snapshot(STUDIES / "cold-publisher-01.json")["report"]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Optional SHA-256-named homepage files")
    args = parser.parse_args()
    print("Homepage predictions", verify(args.cache))
    print("Same publisher, retrospective only", october())
