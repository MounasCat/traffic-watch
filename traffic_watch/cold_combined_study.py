"""Paired V42 homepage experiment. No online queries or selection using the outcome."""

import argparse
import json
from datetime import datetime

from . import (
    cold_cadence,
    cold_citations,
    cold_combined,
    cold_controls,
    cold_homepage_study,
    cold_inventory,
    cold_inventory_study,
    cold_links,
    cold_replay,
)
from .cold_followup import pinned
from .small_site import MONTH

OWNERS = "2227e5fb37bcf6b3e148d99333604e50f2258a2ef30ebdb8085703c52e8d9573"
CONTROLS = "638a0912c11e0b4099d32c643dfd234436e51a9ae36d2cede87c888e0f625605"


def invitations(sizes, links):
    """Require a published paired result only if both independent points exist."""
    saved = pinned("combined-owners", OWNERS)
    sites = saved.pop("sites")
    if (
        sizes.keys() != links.keys()
        or len(sizes) != 112
        or saved
        != dict(
            month=MONTH,
            links=cold_homepage_study.LOCK_SHA,
            inventory=cold_inventory_study.OWNERS,
            model=cold_combined.MODEL,
        )
    ):
        raise ValueError("Different homepage study")
    result = {}
    for host, size in sizes.items():
        point = cold_combined.point(size and size["estimate"], links[host])
        if point is not None:
            result[host] = point
    if sites != result:
        raise ValueError("Mismatched combination")
    return result


def control_links(controls):
    data = pinned("combined-controls", CONTROLS)
    rows = data.pop("sites")
    if controls.keys() != rows.keys() or data != dict(
        month=MONTH, controls=cold_controls.DIGEST, limit=100, reference=cold_links.DIGEST
    ):
        raise ValueError("Different control group or public search")
    counts = {}
    for h, row in rows.items():
        observed = datetime.fromisoformat(row["observed"])
        if (
            not row["observed"].endswith("Z")
            or observed.date().isoformat() != "2026-12-29"
            or (row["homeSha256"] != controls[h]["home"]["homeSha256"])
        ):
            raise ValueError("Different source page or date")
        counts[h] = cold_links.count(row["counts"])
    return counts


def apply(baseline, inventory, links, *, mapped, primary):
    """Use a fixed fallback order. Never select predictions by looking at PV."""
    if baseline is None and (links is not None or inventory is not None):
        raise ValueError("A comparison cannot replace a missing primary")
    paired = cold_combined.point(inventory, links)
    combined = paired or links or inventory or baseline
    return dict(
        homepage=baseline,
        posts=inventory or baseline,
        citations=links or baseline,
        combined=combined,
        paired=paired is not None,
        availableLinks=primary if mapped else (links or baseline),
        availableCombined=primary if mapped else combined,
    )


def replay():
    """Retain exactly the contexts, folds and availability from the prior studies."""
    rows = cold_inventory_study.historical()
    inventories = pinned("inventory", cold_inventory_study.HOMES)
    controls = pinned("controls", cold_controls.DIGEST)
    control_counts = control_links(controls)
    links = cold_links.reference()
    contexts = cold_cadence.contexts()
    homes = {h: home for h, _, home, *_ in cold_replay.previous_sites()}
    if homes.keys() != links.keys() or links.keys() != contexts.keys():
        raise ValueError("Unexpected reference panel")
    result = {}
    for panel, cases in rows.items():
        comparisons = []
        for row in cases:
            host = row["host"]
            if panel == "controls":
                home, context = controls[host]["home"], controls[host]["context"]
                count = control_counts[host]
            else:
                home, context = homes[host], contexts[host]
                count = links[host]
            omitted = {
                r["host"] for r in cases if panel == "source" and r["source"] == row["source"]
            }
            articles = cold_inventory.forecast(host, home, inventories[host], exclude=omitted)
            cited = cold_links.forecast(host, home, context, count, exclude=omitted)
            points = apply(
                row["masked"],
                articles and articles["estimate"],
                cited,
                mapped=row["mapped"],
                primary=row["primary"],
            )
            if points["posts"] != row["maskedWithSize"]:
                raise ValueError("Inventory point changed")
            fields = {
                k: row[k] for k in ("host", "source", "filing", "mapped", "actual", "primary")
            }
            comparisons.append(dict(**fields, **points))
        result[panel] = comparisons
    return result


def summary(rows):
    main = rows["site"]
    groups = dict(
        rows,
        transfer=[r for r in main if r["source"] == "transfer"],
        unmapped=[r for r in main if not r["mapped"]],
        filing=[r for r in main if r["filing"]],
        small=[r for r in main if r["actual"] < 1_000],
        overlap=[r for r in main if r["paired"]],
    )
    return {
        k: dict(
            pairs=sum(r["paired"] for r in cases),
            **{
                field: cold_citations.summary(cases, field)
                for field in (
                    "homepage",
                    "posts",
                    "citations",
                    "combined",
                    "primary",
                    "availableLinks",
                    "availableCombined",
                )
            },
        )
        for k, cases in groups.items()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rows", action="store_true", help="Include all predictions before aggregation"
    )
    args = parser.parse_args()
    owners = invitations(
        cold_inventory_study.invitation_points(), cold_homepage_study.linked_estimates()
    )
    rows = replay()
    report = dict(month=MONTH, unscoredPairs=len(owners), summary=summary(rows))
    if args.rows:
        report["rows"] = rows
    print(json.dumps(report, indent=2, allow_nan=False))
