"""Offline stress tests of public links on known historical results.

Distinct linking repository owners and issue authors are counted separately.
Each count is censored and cannot establish how many visitors followed a link.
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
ISSUES = STUDIES / "cold-issue-links.json"
CAPS = (55, 100)


def matches(pair, limit: int) -> int:
    """Read one [results returned, qualifying accounts] pair."""
    returned, accounts = pair
    if (
        type(returned) is not int
        or type(accounts) is not int
        or not 0 <= accounts <= returned <= limit
    ):
        raise ValueError("Invalid public search counts")
    return accounts


def issue_authors(path=ISSUES):
    """Only issue bodies last updated before the observation month."""
    record = load_snapshot(path)
    if (
        record["month"] != MONTH
        or record["observed"] != "2026-12-27"
        or record["updatedBefore"] != "2026-10-31"
    ):
        raise ValueError("Different issue search window")
    return {h: matches(pair, 100) for h, pair in record["sites"].items()}


def citations(path=COUNTS):
    record = load_snapshot(path)
    if record["month"] != MONTH or record["observed"] != "2026-12-27":
        raise ValueError("Different period for citation comparison")
    return {
        cap: {h: matches(pair[str(cap)], cap) for h, pair in record["sites"].items()}
        for cap in CAPS
    }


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
    sources = {**citations(), "issue-authors": issue_authors()}
    for cap, refs in sources.items():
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
