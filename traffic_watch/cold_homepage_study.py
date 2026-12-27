"""Withhold the target's sitemap to approximate a homepage-only query.

All 45 historical answers were known. This is a sensitivity check. Six sites
already lacked a usable map. The other maps are hidden from the prediction,
never from the training folds of the three structural comparators.
"""

import json
from dataclasses import replace

from . import (
    cold_activity,
    cold_cadence,
    cold_citations,
    cold_links,
    cold_reference,
    cold_replay,
    small_capacity,
    small_site,
)

METHODS = ("v37", "v38", "v40", "links55", "links100")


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
    print(json.dumps(dict(summary=summarize(scores), rows=scores), indent=2, allow_nan=False))
