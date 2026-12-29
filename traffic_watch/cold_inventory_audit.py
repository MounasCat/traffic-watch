"""Validate pre-publication captures, exclusions and the separate public PV report."""

import argparse
import json
import re
from pathlib import Path

from . import cold_inventory
from .cold_directory import host_report, timestamp
from .cold_followup import pinned, replay_batch
from .small_site import MONTH

DIGEST = "990311ee7d4d9669f9e6bb85edf26fce929cb9c4baca8058bfda752b2a0a540d"


def replay_inventory(batch, info, captures, cache=None):
    """Check the second forecast against the exact bytes used for the primary."""
    manifest = pinned(f"inventory-{batch}", info["inventory"])
    records = manifest.pop("sites")
    if records.keys() != captures.keys() or manifest != dict(
        month=MONTH, model=cold_inventory.MODEL, captureSha256=info["capture"]
    ):
        raise ValueError("Missing inventory lock or different captures")
    for host, capture in captures.items():
        site = capture["site"]
        source = records[host]["source"]
        check = None
        if capture["primary"] and not site["map"]:
            home = site["home"]
            if cache is not None:
                raw = (cache / home["homeSha256"]).read_bytes()
                if source != cold_inventory.evidence(raw, host):
                    raise ValueError("Changed homepage inventory")
            check = cold_inventory.forecast(host, home, source)
        elif source is not None:
            raise ValueError("Inventory requires an unmapped prediction")
        if records[host] != dict(source=source, check=check):
            raise ValueError("Different inventory estimate")


def review(audit, cache=None):
    """Classify every first attempt. Never calculate an eligible score from a partial series."""
    if audit["month"] != MONTH or set(audit["batches"]) != {"21", "22", "23"}:
        raise ValueError("Different cohort")
    observed = {h: timestamp(t) for h, t in audit["firstReview"].items()}
    outcomes, exclusions = {}, {}
    for batch, info in audit["batches"].items():
        if not re.fullmatch("[a-f0-9]{40}", info["commit"]):
            raise ValueError("Invalid publication")
        captures = replay_batch(batch, info, cache)
        replay_inventory(batch, info, captures, cache)
        published = timestamp(info["published"])
        for host, capture in captures.items():
            if host in exclusions or host not in observed or observed[host] <= published:
                raise ValueError("Missing, duplicate or premature review")
            exclusions[host] = info["exclusions"][host]
            if host in audit["reports"]:
                outcomes[host] = host_report(host, audit["reports"][host], capture, observed[host])
    if exclusions.keys() != observed.keys():
        raise ValueError("Different set of attempts")
    for key, reason in (
        ("reports", "incomplete-calendar"),
        ("robots", "share-disallowed"),
        ("articles", "deduplicated-articles-only"),
        ("posts", "other-product-no-host-pv"),
    ):
        if {h for h, r in exclusions.items() if r == reason} != audit[key].keys():
            raise ValueError("Changed dashboard scope or screening outcome")
        if key == "reports":
            continue
        for host, item in audit[key].items():
            if timestamp(item["at"]) < observed[host] or not re.fullmatch(
                r"[0-9a-f]{64}", item["sha256"]
            ):
                raise ValueError("Invalid policy or scope evidence")
            if key == "posts" and item["url"] != f"https://{host}/article/2026-summary-review":
                raise ValueError("Wrong year-end review")
            if key == "articles" and item["url"] != f"https://{host}/stats/":
                raise ValueError("Wrong publisher")
    if len(exclusions) != sum(
        len(audit[key]) for key in ("reports", "robots", "articles", "posts")
    ):
        raise ValueError("Missing qualification decision")
    return dict(month=MONTH, exclusions=exclusions, incomplete=outcomes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache", type=Path, help="Optional directory of original captures by hash"
    )
    args = parser.parse_args()
    print(json.dumps(review(pinned("inventory-audit", DIGEST), args.cache), indent=2))
