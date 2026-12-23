"""Cross-check a publisher's daily PV against cumulative counter boundaries.

Only a monthly fact and source hashes ship with the project. The optional
source replay reads dated public releases in memory, never individual events.
"""

import argparse
import json
from datetime import date, datetime
from hashlib import sha256

from .io import json_bytes
from .nextfield import unique
from .partial_prior import project
from .signal_sources import STUDIES
from .sitemap_month import fetch_public

HOST = "fangtuo.top"
REPO = "letuluvme-hub/tonyfang"
PATH = "data/stats.json"
COUNTS = STUDIES / "fangtuo-month.json"
PRIOR = STUDIES / "fangtuo-prior.json"
LOCK = STUDIES / "small-lock-fangtuo-01.json"
DIGESTS = {
    COUNTS: "85fb120b6d532f5c9bdd3ff3489a2316807569e58b10a711ad7b16580daa450b",
    PRIOR: "5e98910c5a133de07e619fe5877e2b760b976a11f0ca4a637727e459ecadf5d5",
    LOCK: "b3e92293ff0a7cfafa32f46674371071631194b90eb715fbfd54223d4265de81",
}


def pinned(path):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != DIGESTS[path]:
        raise ValueError("Changed prediction or publisher evidence")
    return json.loads(raw, object_pairs_hook=unique)


def download(revision):
    return fetch_public(f"https://raw.githubusercontent.com/{REPO}/{revision}/{PATH}")


def counts(snapshot, month, length, *, allow_gap=False):
    """Never silently coerce an absent count into zero."""
    result = []
    for day in range(1, length + 1):
        field = f"{month}-{day:02d}"
        row = snapshot["days"].get(field)
        if allow_gap and row is None and field not in snapshot["days"]:
            result.append(None)
            continue
        value = row.get("pv") if isinstance(row, dict) else None
        if type(value) is not int or value < 0:
            raise ValueError("Missing or invalid daily PV")
        result.append(value)
    return result


def at_open(snapshot, ref):
    """Back out only this month's activity up to the update, including that day."""
    last = datetime.strptime(snapshot["updatedAt"], "%Y-%m-%d %H:%M").date()
    first = date.fromisoformat(ref["boundary"])
    if (
        ref["updatedAt"] != snapshot["updatedAt"]
        or last.replace(day=1) != first
        or last.day != ref["partialDays"]
    ):
        raise ValueError("Unexpected boundary date")
    pv = snapshot["totals"]["pv"]
    partial = sum(counts(snapshot, first.strftime("%Y-%m"), last.day))
    if type(pv) is not int or pv < partial:
        raise ValueError("Invalid cumulative PV")
    return pv - partial


def reconcile(evidence, prior, fetch):
    def read(ref):
        raw = fetch(ref["revision"])
        if sha256(raw).hexdigest() != ref["sha256"]:
            raise ValueError("Changed publisher snapshot")
        return json.loads(raw, object_pairs_hook=unique)

    boundaries = {}
    for ref in evidence["boundaries"]:
        item = read(ref)
        opened = ref["boundary"]
        value = at_open(item, ref)
        if boundaries.setdefault(opened, value) != value:
            raise ValueError("Inconsistent cumulative boundary")
        if opened == "2026-11-01":
            days = counts(item, "2026-10", 31, allow_gap=True)
            reported = {i: v for i, v in enumerate(days, 1) if v is not None}
            if (
                sha256(json_bytes(days)).hexdigest() != prior["daysSha256"]
                or len(reported) != prior["reportedDays"]
                or 21 in reported
                or sum(reported.values()) != prior["observedSum"]
                or project(reported) != prior["estimate"]
            ):
                raise ValueError("October evidence differs from the prior-only forecast")

    whole = boundaries["2026-12-01"] - boundaries["2026-11-01"]
    if whole != evidence["pageviews"]:
        raise ValueError("Cumulative difference changed")
    for ref in evidence["daily"]:
        days = counts(read(ref), "2026-11", 30)
        if sha256(json_bytes(days)).hexdigest() != evidence["daysSha256"] or sum(days) != whole:
            raise ValueError("Daily and cumulative PV differ")


def build(fetch=None):
    evidence, prior, lock = (pinned(p) for p in (COUNTS, PRIOR, LOCK))
    if fetch is not None:
        reconcile(evidence, prior, fetch)
    site = lock["sites"][HOST]
    actual = evidence["pageviews"]
    points = {
        "structure": site["v36"]["estimate"],
        "revised": site["capacity"]["estimate"],
        "partial": prior["estimate"],
    }
    ref = evidence["daily"][-1]
    series = {
        "provider": "Fangtuo",
        "scope": evidence["scope"],
        "timeZone": evidence["timeZone"],
        "catalog": f"https://github.com/{REPO}/blob/{ref['revision']}/{PATH}",
        "months": {evidence["month"]: actual},
    }
    return series, {
        method: dict(
            estimate=pv,
            factor=round(max(pv / actual, actual / pv), 4),
            hit=5 * max(pv, actual) < 9 * min(pv, actual),
        )
        for method, pv in points.items()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--verify-source", action="store_true", help="Read five public snapshots from GitHub"
    )
    args = parser.parse_args()
    print(build(download if args.verify_source else None))
