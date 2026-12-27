"""Replay the later public leads without adding them to private owner reports.

Aggregate captures and citation counts are fixed before any disclosure.
Each alternative stays attached to the same opportunity as the primary point.
"""

import argparse
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from . import (
    cold_activity,
    cold_activity_study,
    cold_cadence,
    cold_citations,
    cold_links,
    cold_owners,
    cold_pairs,
    cold_reference,
)
from .signal_sources import STUDIES
from .small_site import MONTH
from .small_snapshot import load_snapshot

COMMITTED = "2026-12-27T21:39:07+00:00"
DIGESTS = {
    "lock": "6a55e991a750d30319373cd0dc5dcfeb66d48786ea3170c9a522e176d17ddb0e",
    "activity": "4c6655ae811e53e3b27fc7b009052977517608aed6aa81b640dde32763f0c245",
    "citations": "e0c06c6fa3d1c88c33458697c4e013730b41b2301a2e91a8cf4e1476cdfedcfd",
}


def pinned(kind):
    path = STUDIES / f"cold-{kind}-05.json"
    if sha256(path.read_bytes()).hexdigest() != DIGESTS[kind]:
        raise ValueError("The public records have changed")
    return load_snapshot(path)


def citation_point(host, record, count, observed):
    pool = cold_reference.peers(host)
    if len(pool) != 36:
        raise ValueError("An evaluated site overlaps the calibration panel")
    donors = [(peer.response, observed[h]) for h, peer in pool.items()]
    point = record["challenger"]
    before = point["estimate"] if point else None
    return cold_citations.adjust(before, count, donors, soften=True)


def verify_captures(cache: Path | None = None):
    held = pinned("lock")
    sites = held.pop("sites")
    if held != dict(
        month=MONTH,
        primary="v37-structure",
        challenger="v38-cadence",
        calibration=cold_reference.DIGEST,
        inputs=cold_cadence.DIGEST,
    ):
        raise ValueError("Unexpected base model or month")
    references = pinned("citations")
    counts = references.pop("sites")
    if counts.keys() != sites.keys() or references != dict(
        month=MONTH,
        model="v38-citations-half",
        limit=100,
        observed="2026-12-27",
        captureSha256=DIGESTS["lock"],
    ):
        raise ValueError("Citation opportunity mismatch")
    observed = cold_citations.citations()[100]
    activity = {}
    for host, row in sites.items():
        cold_pairs.verify_capture(host, row, cache, legacy_filing=True)
        last = datetime.fromisoformat(row["history"][-1]["at"])
        if last.astimezone(UTC) > datetime.fromisoformat(COMMITTED):
            raise ValueError("Capture after prediction lock")
        site = row["site"]
        extra = None
        if row["primary"]:
            extra = cold_activity.forecast(host, site["home"], site["map"], row["context"])
        activity[host] = dict(
            homeSha256=site["home"]["homeSha256"] if site else None,
            point=cold_owners.limits(extra),
        )
        saved = counts[host]
        n = saved["owners"]
        if (
            type(n) is not int
            or type(saved["returned"]) is not int
            or not 0 <= n <= saved["returned"] <= 100
            or citation_point(host, row, n, observed) != saved["estimate"]
        ):
            raise ValueError("Citation estimate changed")
        outside = cold_links.count([saved["returned"], n, saved["directories"]])
        home_links = None
        if row["primary"] is not None and site["map"] is None:
            home_links = cold_links.forecast(host, site["home"], row["context"], outside)
        if saved["homeLinks"] != home_links:
            raise ValueError("Homepage comparison changed")
    expected = cold_activity_study.manifest(captureSha256=DIGESTS["lock"], sites=activity)
    if expected != pinned("activity"):
        raise ValueError("Activity forecast changed")
    return sites


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    cases = verify_captures(args.cache)
    print(len(cases), "public leads,", sum(bool(c["primary"]) for c in cases.values()), "points")
