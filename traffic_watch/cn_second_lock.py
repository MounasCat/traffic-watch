"""Check the second set of V36 predictions and a separate earlier-month supplement."""

import argparse
from pathlib import Path

from . import cn_followup, cn_history, cn_verified
from .cn_external import gate, observations
from .cn_months import previous_case
from .cn_verified import point_metrics
from .io import write_json
from .signal_sources import PUBLIC, STUDIES, load
from .small_site import MONTH

INPUT = STUDIES / "cn-transfer.json"
BACKFILL = STUDIES / "cn-backfill.json"
OUTPUT = PUBLIC / "cn-transfer.json"
RESULTS = STUDIES / "cn-transfer-results.json"
LOCKS = {
    "06": "8a6f1d3db7cb9b019f9f5e7b604bf2c2f560ca74b5f3a4f45deb90bb54bef17f",
    "08": "4a4095aec40fadce29122e7933438ead85fd89413e888d6f5883efd545b1f6ff",
    "09": "550c1dc118fa8f78cc25f34eee7e8933f24998ee7722108137d6474bef843d9a",
    "10": "b6ea6a4d54919dc8eed06288884f981626a451adf27b7a1eede0c1d7e425cffa",
}


def eligible_to_replace(rows):
    """Use the original, unrounded gate in both directions to rule out ties."""
    if any(not r["v36"] or not r["capacity"] for r in rows):
        return False
    forward = [dict(r, baseline=r["v36"], estimate=r["capacity"]) for r in rows]
    reverse = [dict(r, baseline=r["capacity"], estimate=r["v36"]) for r in rows]
    return gate(forward) and not gate(reverse)


def before_transfer():
    sites = cn_history.registry()
    for host, extra in cn_history.validate(load(cn_history.INPUT), sites).items():
        sites[host]["months"].update(extra)
    sites.update(load(cn_verified.INPUT)["sites"])
    sites.update(load(cn_followup.INPUT)["sites"])
    return sites


def backfill(cache):
    """Never add newly recovered historical counts to a frozen training panel."""
    prior = before_transfer()
    additions = cn_history.validate(load(BACKFILL), prior, cache)
    history = []
    for host, periods in additions.items():
        site = prior[host]
        extended = dict(site, months=periods | site["months"])
        for month in sorted(extended["months"]):
            if previous_case(host, site, month):
                continue
            case = previous_case(host, extended, month)
            if case:
                history.append(case)
    rows = observations({h: dict(prior[h], months=periods) for h, periods in additions.items()})
    return rows, history


def build(cache=None):
    locked = cn_followup.forecasts(LOCKS)
    sites = cn_followup.verify(load(INPUT), locked, cache, revised=True)
    report = cn_followup.score(sites, locked, locks=LOCKS)
    for row in report["rows"]:
        fixed = locked[row["host"]]
        revised = fixed["capacity"] or {}
        if "links" in fixed:
            row["linkEstimate"] = (fixed["links"] or {}).get("estimate")
        row.update(
            capacity=revised.get("estimate"),
            capacityLow=revised.get("low"),
            capacityHigh=revised.get("high"),
            capacityWithPrior=row["prior"] or revised.get("estimate"),
        )
    primary = [r for r in report["rows"] if r["month"] == MONTH and r["cohort"] == "primary"]
    checks = report["checks"]
    checks["capacity"] = point_metrics(primary, "capacity")
    checks["capacity"]["inInterval"] = sum(
        r["capacityLow"] <= r["actual"] <= r["capacityHigh"] for r in primary if r["capacity"]
    )
    checks["capacityWithPrior"] = point_metrics(primary, "capacityWithPrior")
    checks["capacityFiling"] = point_metrics([r for r in primary if r["filing"]], "capacity")
    # The optional link model starts after batch 08. Use exactly the same
    # subset for its comparators, including hosts where a model abstains.
    link_subset = [r for r in primary if "linkEstimate" in r]
    checks["links"] = {
        field: point_metrics(link_subset, field)
        for field in ("v36", "capacity", "linkEstimate")
    }
    checks["replace"] = eligible_to_replace(primary)
    older, history = backfill(cache)
    checks["newEarlierPairs"] = point_metrics(history, "estimate")
    report["earlierPairs"] = history
    rows = observations(sites) + older
    if len({(r["host"], r["period"]) for r in rows}) != len(rows):
        raise ValueError("An observation was counted twice")
    return {"rows": rows}, report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Optional SHA-256 evidence directory")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    public, report = build(args.cache)
    for dest, data in [(OUTPUT, public), (RESULTS, report)]:
        if args.check:
            if load(dest) != data:
                parser.error("Outdated " + dest.name)
        else:
            write_json(dest, data)
    print(report["checks"])
