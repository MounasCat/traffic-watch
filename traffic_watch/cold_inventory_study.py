"""Reproduce the V41 no-map experiment and the unscored invitations offline."""

import argparse
import json
from collections import Counter

from . import (
    cold_cadence,
    cold_calendar,
    cold_citations,
    cold_controls,
    cold_home,
    cold_homepage_study,
    cold_inventory,
    cold_links,
    cold_owners,
    cold_replay,
)
from .cold_followup import pinned
from .small_site import MONTH
from .small_snapshot import load_snapshot

HOMES = "a3408074eb6a1114ef81cabe319629cfdeb641490848d2d688d38200744c59bb"
OWNERS = "ee55c0ff0a38c0ad0c37571c86f3272684fe8ddce519fcc46daa99e4e468b8fc"


def invitation_points():
    """Recompute comparisons only. There is no owner traffic in these files."""
    saved = pinned("inventory-owners", OWNERS)
    rows = saved.pop("sites")
    if saved != dict(month=MONTH, model=cold_inventory.MODEL):
        raise ValueError("Wrong reporting period or method")
    home_only = pinned("cn-home-01", cold_home.LOCK_SHA)["sites"]
    older = cold_owners.sites()
    if home_only.keys() & older.keys():
        raise ValueError("Duplicate invitation")
    homes = {h: r["home"] for h, r in older.items() if r["map"] is None}
    homes.update({h: r["home"] for h, r in home_only.items()})
    if len(rows) != 112 or rows.keys() != {h for h, v in homes.items() if cold_links.eligible(v)}:
        raise ValueError("Homepage invitations changed")
    points = {}
    for h, row in rows.items():
        check = cold_inventory.forecast(h, homes[h], row["source"])
        if check != row["check"]:
            raise ValueError("Changed inventory estimate")
        points[h] = check
    return points


def invitations():
    return dict(Counter(c["method"] if c else "unavailable" for c in invitation_points().values()))


def historical():
    """Pair identical opportunities by host. Never substitute a masked result for a map."""
    items = pinned("inventory", HOMES)
    controls = pinned("controls", cold_controls.DIGEST)
    original = cold_calendar.frozen()  # validates the published prediction hashes
    cases = {h: values for h, *values in cold_replay.previous_sites()}
    if cases.keys() != original.keys() or items.keys() != cases.keys() | controls.keys():
        raise ValueError("Changed historical sample")
    contexts = cold_cadence.contexts()
    live = load_snapshot(cold_replay.RESULTS)["rows"]
    result = {}
    for key in ("site", "source"):
        maps = {r["host"]: r for r in live[key] + live["transfer"]}
        if maps.keys() != cases.keys():
            raise ValueError("Missing baseline")
        rows = []
        for host, (source, home, snap, filing, actual) in cases.items():
            withheld = {h for h, v in cases.items() if key == "source" and v[0] == source}
            before = maps[host]
            if before["actual"] != actual or before["filing"] != bool(filing):
                raise ValueError("Changed label or filing")
            row = compare(
                host, home, items[host], contexts, withheld, before["estimate"], bool(snap)
            )
            rows.append(dict(**row, source=source, filing=bool(filing), actual=actual))
        result[key] = rows
    outside = []
    for row in cold_controls.observations():
        if row["month"] != MONTH:
            continue
        h = row["host"]
        control = controls[h]
        points = compare(h, control["home"], items[h], contexts, (), row["V37"], control["map"])
        outside.append(dict(**points, source="control", filing=row["filing"], actual=row["actual"]))
    result["controls"] = outside
    return result


def compare(host, home, record, contexts, exclude, primary, mapped):
    """No access to the answer. A missing hint falls back to the same V37 estimate."""
    item = cold_inventory.check(record, home)
    masked = None
    if home["links"] and (home["datedDays"] or home["archive"]):
        masked = cold_homepage_study.structural(host, home, None, contexts, exclude)
    if not mapped and masked != primary:
        raise ValueError("Different baseline for an unmapped site")
    check = cold_inventory.forecast(host, home, record, exclude=exclude)
    if check and masked is None:
        raise ValueError("An auxiliary comparison cannot replace an abstention")
    alternate = check["estimate"] if check else masked
    return dict(
        host=host,
        mapped=mapped,
        inventory=item,
        masked=masked,
        maskedWithSize=alternate,
        primary=primary,
        availableWithSize=primary if mapped else alternate,
    )


def summarize(results):
    groups = dict(results)
    original = groups["site"]
    groups.update(
        unmapped=[r for r in original if not r["mapped"]],
        transfer=[r for r in original if r["source"] == "transfer"],
        filing=[r for r in original if r["filing"]],
        small=[r for r in original if r["actual"] < 1000],
    )
    return {
        k: {
            name: cold_citations.summary(rows, name)
            for name in ("masked", "maskedWithSize", "primary", "availableWithSize")
        }
        for k, rows in groups.items()
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", action="store_true", help="Include the paired historical points")
    args = parser.parse_args()
    cases = historical()
    report = dict(month=MONTH, invitations=invitations(), summary=summarize(cases))
    if args.rows:
        report["rows"] = cases
    print(json.dumps(report, indent=2, allow_nan=False))
