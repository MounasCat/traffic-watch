"""Withhold the target's sitemap to approximate a homepage-only query.

All 45 historical answers were known. This is a sensitivity check. Six sites
already lacked a usable map. The other maps are hidden from the prediction,
never from the training folds of the three structural comparators.
"""

import json
from dataclasses import replace
from hashlib import sha256

from . import (
    cold_activity,
    cold_cadence,
    cold_citations,
    cold_home,
    cold_links,
    cold_owners,
    cold_reference,
    cold_replay,
    small_capacity,
    small_site,
)
from .signal_sources import STUDIES
from .small_snapshot import load_snapshot

LOCK = STUDIES / "cold-link-lock.json"
LOCK_SHA = "9cc47ac9f730eccc91b978f9c7adca8b0a505fab57357963e27026ff6d34fe92"
METHODS = ("v37", "v38", "v40", "links55", "links100")


def linked_estimates():
    """Check all 112 invitation estimates without fetching a single link."""
    if sha256(LOCK.read_bytes()).hexdigest() != LOCK_SHA:
        raise ValueError("Home-link prediction lock changed")
    saved = load_snapshot(LOCK)
    sites = saved.pop("sites")
    if saved != dict(
        month=small_site.MONTH,
        model=cold_links.MODEL,
        observed="2026-12-27",
        limit=100,
        reference=cold_links.DIGEST,
    ):
        raise ValueError("Unexpected home-link study")
    source = cold_owners.sites()
    inputs = load_snapshot(cold_owners.CONTEXT)
    homes = {
        h: (row["home"], inputs[h]["context"]) for h, row in source.items() if row["map"] is None
    }
    if sha256(cold_home.LOCK.read_bytes()).hexdigest() != cold_home.LOCK_SHA:
        raise ValueError("Homepage cohort changed")
    for host, row in load_snapshot(cold_home.LOCK)["sites"].items():
        if host in source:
            raise ValueError("Overlapping cohorts")
        home = row["home"]
        homes[host] = (home, dict(row["context"], homeSha256=home["homeSha256"]))

    selected = {h for h, (home, _) in homes.items() if cold_links.eligible(home)}
    if len(selected) != 112 or sites.keys() != selected:
        raise ValueError("Different homepage invitations")
    verified = {}
    for host, row in sites.items():
        home, ctx = homes[host]
        count = cold_links.count(row["counts"])
        point = cold_links.forecast(host, home, ctx, count)
        if point != row["estimate"] or row["homeSha256"] != home["homeSha256"]:
            raise ValueError("Different homepage or link forecast")
        verified[host] = point
    return verified


def structural(host, home, context, contexts, omitted, transform=None):
    """Return only the ordinary fitted point. No intervals are refitted here."""
    sparse, x = small_capacity.features(home)
    peers = cold_reference.peers(host, exclude=omitted)
    rows = []
    for name, peer in peers.items():
        if peer.landing == sparse:
            if transform:
                values = transform(sparse, peer.features, cold_cadence.check(contexts[name]))
                peer = replace(peer, features=values)
            rows.append(peer)
    if len(rows) < 4:
        return None
    if transform:
        x = transform(sparse, x, cold_cadence.check(context, home))
    return round(small_site.fit(rows).predict(x))


def replay():
    cases = {host: fields for host, *fields in cold_replay.previous_sites()}
    contexts = cold_cadence.contexts()
    refs = {n: cold_links.reference(n) for n in (55, 100)}
    tables = (contexts, *refs.values())
    if len(cases) != 45 or any(table.keys() != cases.keys() for table in tables):
        raise ValueError("Different homepage cohorts")
    result = {}
    for panel in ("host", "source"):
        rows = []
        for host, (source, home, snapshot, filing, actual) in cases.items():
            omitted = {
                name
                for name, fields in cases.items()
                if panel == "source" and source != "transfer" and fields[0] == source
            }
            row = dict(
                host=host,
                actual=actual,
                filing=bool(filing),
                transfer=source == "transfer",
                hadMap=snapshot is not None,
            )
            if not home["links"] or not (home["datedDays"] or home["archive"]):
                row.update(dict.fromkeys(METHODS))
            else:
                args = (host, home, contexts[host], contexts, omitted)
                row["v37"] = structural(*args)
                row["v38"] = structural(*args, cold_cadence.adjust)
                row["v40"] = structural(*args, cold_activity.adjust)
                for limit, counts in refs.items():
                    point = cold_links.forecast(
                        host,
                        home,
                        contexts[host],
                        counts[host],
                        exclude=omitted,
                        limit=limit,
                    )
                    # An inapplicable comparison leaves the original available.
                    row["links" + str(limit)] = point if point is not None else row["v37"]
            rows.append(row)
        result[panel] = rows
    return result


def summarize(result):
    rows = result["host"]
    groups = {
        **result,
        "filing": [r for r in rows if r["filing"]],
        "transfer": [r for r in rows if r["transfer"]],
        "naturallyMissing": [r for r in rows if not r["hadMap"]],
        "masked": [r for r in rows if r["hadMap"]],
    }
    return {
        group: {key: cold_citations.summary(cases, key) for key in METHODS}
        for group, cases in groups.items()
    }


if __name__ == "__main__":
    scores = replay()
    report = dict(
        lockedHomepagePoints=len(linked_estimates()), summary=summarize(scores), rows=scores
    )
    print(json.dumps(report, indent=2, allow_nan=False))
