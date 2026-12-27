"""Reconcile a local folder of owner summaries against the V37–V40 invitations.

This is an arithmetic check. A reviewer must independently establish consent,
site ownership, coverage, the clock and independence before comparing scores.
The report omits names and PV. Treat even aggregate scores as private.
"""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

from . import (
    cold_activity_study,
    cold_citations,
    cold_home,
    cold_homepage_study,
    cold_owners,
    cold_reference,
    cold_replay,
)
from .counter_51 import month_dates
from .small_site import MONTH
from .small_snapshot import load_snapshot

DAYS = month_dates(MONTH)
LIMIT = 8192
MANUAL = "reviewed.csv"
OWNER_SHA = "61508b8ff325940db61544539aaceb525b4a4c707add934865fc6691ccfc1976"
ACTIVITY_SHA = "349b6d8dffac56762dfb08a876ef187d1229c4af688adea92f4476722cbc3b09"


def ledger():
    """Join both original cohorts. Retain every rejection and comparison point."""

    def original(path, expected):
        if sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("The published pre-disclosure lock changed")
        return load_snapshot(path)

    a = original(cold_owners.OUTPUT, OWNER_SHA)
    b = original(cold_home.LOCK, cold_home.LOCK_SHA)
    research = original(cold_activity_study.LOCK, ACTIVITY_SHA)
    sites = a["sites"] | b["sites"]
    if (
        len(sites) != 177
        or len(a["sites"]) + len(b["sites"]) != len(sites)
        or any(x["month"] != MONTH for x in (a, b, research))
        or research["sites"].keys() != sites.keys()
    ):
        raise ValueError("Different invitation set")
    result = {}
    for host, entry in sites.items():
        extra = research["sites"][host]
        if extra["homeSha256"] != entry.get("home", entry)["homeSha256"]:
            raise ValueError("Mismatched homepage")
        points = dict(v37=entry["primary"], v38=entry["challenger"], v40=extra["point"])
        if len({p is None for p in points.values()}) != 1:
            raise ValueError("Models must cover the same opportunities")
        result[host] = points
    return result


def lines(path: Path, header: str, limit=LIMIT):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a local regular file")
    with path.open("rb") as source:
        raw = source.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("File too large")
    data = raw.decode("utf-8-sig").strip().splitlines()
    if not data or data[0] != header:
        raise ValueError("Unexpected columns")
    for line in data[1:]:
        first, second = line.split(",")
        yield first.strip(), second.strip()


def reconcile(path: Path):
    """Read exactly the same two columns as the browser template."""
    values = {}
    for day, raw in lines(path, "date,pv"):
        if day in values or not re.fullmatch(r"[0-9]{1,16}", raw) or int(raw) >= 2**53:
            raise ValueError("Duplicate date or invalid pageviews")
        values[day] = int(raw)
    if values.keys() != {*DAYS, MONTH}:
        raise ValueError("Expected the entire reporting month")
    total = values.pop(MONTH)
    if sum(values.values()) != total:
        raise ValueError("Daily and monthly PV differ")
    return total, min(values.values()) == 0


def approved(folder, candidates):
    """A separate human decision, never inferred from PV or prediction accuracy."""
    path = folder / MANUAL
    if not path.exists() and not path.is_symlink():
        return set()
    hosts, publishers, roots = set(), set(), set()
    for host, group in lines(path, "host,publisher", 65536):
        root = cold_reference.boundary(host)
        if (
            host not in candidates
            or host in hosts
            or root in roots
            or group in publishers
            or not re.fullmatch(r"[1-9][0-9]{0,5}", group)
        ):
            raise ValueError("Check reviewed hosts and publisher groups")
        hosts.add(host)
        publishers.add(group)
        roots.add(root)
    return hosts


def homepage_comparison(primary):
    """Compare only the prespecified homepage subgroup, alongside the full test."""
    if not primary:
        return None
    links = cold_homepage_study.linked_estimates()
    paired = [dict(row, linked=links[row["host"]]) for row in primary if row["host"] in links]
    if not paired:
        return None
    return dict(
        v37=cold_citations.summary(paired, "estimate"),
        homeLinks=cold_citations.summary(paired, "linked"),
    )


def audit(folder: Path):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("Expected a private folder")
    candidates = ledger()
    confirmed = approved(folder, candidates)
    received = {}
    for path in folder.iterdir():
        if path.name == MANUAL or path.suffix.lower() != ".csv":
            continue
        if path.suffix != ".csv" or path.stem in received:
            raise ValueError("Use one lowercase .csv file per host")
        received[path.stem] = path
    if not (confirmed <= received.keys() <= candidates.keys()):
        raise ValueError("Missing reviewed file or unknown host")
    scores = {model: [] for model in ("v37", "v38", "v40")}
    pending = gaps = zero = 0
    for host, path in received.items():
        actual, gap = reconcile(path)
        if not actual:
            zero += 1
        elif gap:
            gaps += 1
        elif host not in confirmed:
            pending += 1
        else:
            for key, point in candidates[host].items():
                # A refusal remains in the denominator for all three models.
                fields = point if point is not None else {"estimate": None}
                scores[key].append(dict(host=host, actual=actual, **fields))
    return dict(
        month=MONTH,
        invitations=len(candidates),
        missing=len(candidates) - len(received),
        unreviewed=pending,
        zeroDays=gaps,
        zeroTotal=zero,
        reviewedPositive=len(scores["v37"]),
        homepageSubgroup=homepage_comparison(scores["v37"]),
        scoresByManualReview=(
            {k: cold_replay.summary(v) for k, v in scores.items()} if scores["v37"] else None
        ),
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args(argv)
    try:
        report = audit(args.folder)
    except (OSError, ValueError):
        # Do not leak local paths, hostnames or pasted data into a console log.
        parser.error("Check the invitation, template, totals and review list.")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
