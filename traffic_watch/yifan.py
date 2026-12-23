"""Replay the owner's finalized Cloudflare RUM day totals for one UTC project.

The site tag can cover multiple hosts. Its monthly counts serve only as
supplementary evidence. No regional breakdown or raw file is written to disk.
"""

import argparse
import calendar
import json
from hashlib import sha256

from .io import json_bytes
from .nextfield import unique
from .previous_month import project
from .signal_sources import STUDIES
from .sitemap_month import fetch_public

HOST = "fengyifan.site"
REPO = "yifanfeng97/fengyifan-site"
DAYS = "site/src/data/visitors-daily.json"
SCRIPT = "site/scripts/sync-visitors.mjs"
EVIDENCE = STUDIES / "yifan-months.json"
PRIOR = STUDIES / "yifan-prior.json"
LOCK = STUDIES / "small-lock-yifan-01.json"
DIGESTS = {
    EVIDENCE: "8b1dac4f8a71fbbf31298b03b8002f581a30cdbcf85ec543ca7235848f8b13a7",
    PRIOR: "a78e5ff71fa2d3abe0b03ae9cdc753189b4236c3b4fbac7e7ae3a82d50b5dbfd",
    LOCK: "f88b17b6a3cab7273f6be88dfce1d4f4097de9722edb32bbf52848b4211a9937",
}


def pinned(path):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != DIGESTS[path]:
        raise ValueError("Changed monthly evidence or prediction lock")
    return json.loads(raw, object_pairs_hook=unique)


def download(revision, path):
    return fetch_public(f"https://raw.githubusercontent.com/{REPO}/{revision}/{path}")


def daily(snapshot, month):
    """Read complete days only. The publisher treats an empty, final bucket as zero."""
    year, number = map(int, month.split("-"))
    days = []
    for day in range(1, calendar.monthrange(year, number)[1] + 1):
        line = snapshot.get(f"{month}-{day:02d}")
        if not isinstance(line, dict) or line.get("final") is not True:
            raise ValueError("Missing or provisional UTC day")
        counts = line.get("counts")
        if not isinstance(counts, dict) or any(
            type(n) is not int or n <= 0 for n in counts.values()
        ):
            raise ValueError("Malformed publisher counts")
        days.append(sum(counts.values()))
    return days


def reconcile(evidence, prior, fetch):
    def read(revision, path, digest):
        body = fetch(revision, path)
        if sha256(body).hexdigest() != digest:
            raise ValueError("Changed publisher file")
        return body

    # The first script counted sessions. August straddles the change in metric.
    for label in ("previousCollector", "collector"):
        record = evidence[label]
        read(record["revision"], SCRIPT, record["sha256"])

    for ref in evidence["snapshots"]:
        revision = ref["revision"]
        read(revision, SCRIPT, evidence["collector"]["sha256"])
        raw = read(revision, DAYS, ref["sha256"])
        snapshot = json.loads(raw, object_pairs_hook=unique)
        for month, expected in evidence["months"].items():
            if month >= ref["sourceAt"][:7]:
                continue
            days = daily(snapshot, month)
            digest = sha256(json_bytes(days)).hexdigest()
            if (
                digest != expected["daysSha256"]
                or len(days) != expected["reportedDays"]
                or sum(v > 0 for v in days) != expected["positiveDays"]
                or sum(days) != expected["pageviews"]
            ):
                raise ValueError("Publisher's calendar changed")
            # Rebuild the forecast only from the original November 1 publication.
            if month == prior["priorMonth"] and ref["sourceAt"] == prior["sourceAt"]:
                if (
                    ref["sha256"] != prior["series"]["sha256"]
                    or digest != prior["daysSha256"]
                    or sum(days) != prior["reportedSum"]
                    or project(days) != prior["estimate"]
                ):
                    raise ValueError("Prior forecast does not reproduce")


def build(fetch=None):
    evidence, prior, lock = (pinned(p) for p in (EVIDENCE, PRIOR, LOCK))
    if fetch is not None:
        reconcile(evidence, prior, fetch)
    site = lock["sites"][HOST]
    if any(site[name] is not None for name in ("v36", "capacity", "links")):
        raise ValueError("An abstention changed")
    latest = evidence["snapshots"][-1]["revision"]
    months = {m: v["pageviews"] for m, v in evidence["months"].items()}
    actual, estimate = months[prior["month"]], prior["estimate"]
    series = {
        "provider": "Cloudflare Web Analytics",
        "scope": evidence["scope"],
        "timeZone": evidence["timezone"],
        "catalog": f"https://github.com/{REPO}/blob/{latest}/{DAYS}",
        # The RUM collector may sample page loads and omits unnamed groups.
        "approximate": True,
        "months": months,
    }
    return series, {
        "structure": None,
        "revised": None,
        "links": None,
        "prior": {
            "estimate": estimate,
            "factor": round(max(actual / estimate, estimate / actual), 4),
            "hit": 5 * max(actual, estimate) < 9 * min(actual, estimate),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--verify-source",
        action="store_true",
        help="Verify four source revisions and the collector change on GitHub",
    )
    args = parser.parse_args()
    print(build(download if args.verify_source else None))
