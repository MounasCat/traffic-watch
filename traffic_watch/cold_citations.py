"""Offline stress test of a public-code citation signal on known historical results.

Only the number of distinct repository owners is used. It is a censored
count from public search results rather than a count of incoming visitors.
This experiment never calls GitHub or changes the URL client's forecasts.
"""

from math import exp, log, sqrt

import numpy as np

from . import cold_activity_study, cold_pairs, cold_reference, cold_replay
from .cn_verified import point_metrics
from .signal_sources import STUDIES
from .small_site import MONTH
from .small_snapshot import load_snapshot

COUNTS = STUDIES / "cold-citations.json"
CAPS = (55, 100)


def citations(path=COUNTS):
    record = load_snapshot(path)
    if record["month"] != MONTH or record["observed"] != "2026-12-27":
        raise ValueError("Different period for citation comparison")
    result = {}
    for cap in CAPS:
        refs = {}
        for host, pair in record["sites"].items():
            returned, owners = pair[str(cap)]
            if (
                type(returned) is not int
                or type(owners) is not int
                or not 0 <= owners <= returned <= cap
            ):
                raise ValueError("Invalid public search counts")
            refs[host] = owners
        result[cap] = refs
    return result


def adjust(point, n, donors, *, soften=False):
    """Raise an existing point when a lower-quartile rate suggests more use.

    Each donor supplies its training response and number of referring
    repository owners. Extend the comparison down to the fifth-highest count
    when fewer than five donors match n. Keep ties and ignore zero counts.
    """
    if type(n) is not int or n < 0:
        raise ValueError("Unexpected citation count")
    if point is None or not n:
        return point
    donors = list(donors)
    counts = sorted((c for _, c in donors if c), reverse=True)
    if len(counts) < 5:
        return point
    threshold = min(n, counts[4])
    rates = [log(response / count) for response, count in donors if count >= threshold]
    lower = n * exp(float(np.quantile(rates, 0.25)))
    # A self-link, fork or shared template can masquerade as a recommendation.
    # The second comparison only moves halfway on the log scale.
    return max(point, round(sqrt(point * lower) if soften else lower))


def compare(rows, panels, refs):
    """Use the existing domain and source exclusions for both stages."""
    origins = {r["host"]: r["source"] for r in panels["site"]}
    expected = set(origins) | {r["host"] for r in panels["transfer"]}
    if len(origins) != 36 or len(expected) != 45 or refs.keys() != expected:
        raise ValueError("Reference hosts or citation coverage differ")
    for panel in ("site", "source", "transfer"):
        cases = []
        for row in rows[panel]:
            host = row["host"]
            omitted = ()
            if panel == "source":
                omitted = {h for h, label in origins.items() if label == origins[host]}
            peers = cold_reference.peers(host, exclude=omitted)
            if not peers.keys() <= origins.keys() or host in peers:
                raise ValueError("Unexpected citation reference")
            inputs = [(p.response, refs[h]) for h, p in peers.items()]
            before = row["estimate"]
            after = adjust(before, refs[host], inputs)
            cases.append(
                dict(
                    host=host,
                    actual=row["actual"],
                    filing=row["filing"],
                    before=before,
                    after=after,
                    softened=adjust(before, refs[host], inputs, soften=True),
                )
            )
        yield panel, cases


def summary(rows, field):
    large = sum(
        max(r[field], r["actual"]) >= 5 * min(r[field], r["actual"])
        for r in rows
        if r[field] is not None
    )
    return dict(**point_metrics(rows, field), largeErrors=large)


def replay():
    panels = load_snapshot(cold_replay.RESULTS)["rows"]
    versions = {
        "v38": load_snapshot(cold_pairs.RESULTS)["challengerRows"],
        "v40": load_snapshot(cold_activity_study.REPLAY)["rows"],
    }
    for cap, refs in citations().items():
        for model, rows in versions.items():
            split = dict(compare(rows, panels, refs))
            combined = split["site"] + split["transfer"]
            for name, cases in {
                "byHost": combined,
                "bySource": split["source"] + split["transfer"],
                "transfer": split["transfer"],
                "filing": [r for r in combined if r["filing"]],
                "under1000": [r for r in combined if r["actual"] < 1000],
            }.items():
                if len({r["host"] for r in cases}) != len(cases):
                    raise ValueError("Duplicated site in citation comparison")
                values = {k: summary(cases, k) for k in ("before", "after", "softened")}
                yield cap, model, name, values


if __name__ == "__main__":
    for cap, name, group, values in replay():
        print(cap, name, group, values)
