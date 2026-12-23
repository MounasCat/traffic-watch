"""Replay partial-prior sensitivity separately from observed months and blind forecasts."""

import argparse
from pathlib import Path

from . import cn_discovery, partial_prior
from .cn_months import TZ, read_aggregates
from .cn_verified import point_metrics
from .io import write_json
from .previous_month import BEFORE, CURRENT
from .signal_sources import STUDIES, load

INPUT = STUDIES / "small-partial.json"
RESULTS = STUDIES / "small-partial-results.json"
RULE = "9b5c97fb79b84d40fc76f3f5969c655fa04da372"
TARGETS = frozenset(
    {"inn.nightbugclub.cn", "muyudada.dpdns.org", "blog.xuzhuo.xyz", "wh1tej0ker.github.io"}
)


def predict(host, site, record, cache=None):
    """Reject a mismatched source even when its counts happen to be identical."""
    if BEFORE in site["months"] or list(site["source"]) != [host]:
        raise ValueError("Expected a single host without a complete October report")
    if record is None:
        return None  # No matching pair of public responses. Retain the original forecast.
    if set(record) != {"stats", "daily", "total", "signal"} or any(
        set(record[k]) != {"url", "sha256"} for k in ("stats", "daily")
    ):
        raise ValueError("Invalid partial-month evidence")
    raw = read_aggregates(site, host, BEFORE, record, cache)
    values = record["signal"]
    if not isinstance(values, list) or len(values) != 31:
        raise ValueError("Preserve every calendar position")
    stats = {"pageviews": record["total"]}
    daily = {
        "pageviews": [
            {"x": f"{BEFORE}-{day:02d}", "y": value}
            for day, value in enumerate(values, 1)
            if value is not None
        ]
    }
    days = partial_prior.parse(stats, daily)
    if raw and partial_prior.parse(*raw) != days:
        raise ValueError("Published October signal and original responses differ")
    try:
        return partial_prior.forecast(host, stats, daily, site["share"])
    except ValueError:
        # A reconciled but sparse series can still fail the activity floor.
        return None


def replay(data, cache=None):
    if (
        data["rule"] != RULE
        or data["month"] != BEFORE
        or data["timezone"] != TZ.key
        or data["sites"].keys() != TARGETS
    ):
        raise ValueError("Unexpected group, time range or rule")
    cn_discovery.verify()
    sites = {}
    for name in cn_discovery.GROUPS:
        sites.update(load(STUDIES / (name + ".json"))["sites"])
    partial = {h: predict(h, sites[h], data["sites"][h], cache) for h in sorted(TARGETS)}
    records = []
    for row in load(cn_discovery.RESULTS)["rows"]:
        host = row["host"]
        candidate = partial.get(host)
        if candidate and row["prior"] is not None:
            raise ValueError("Cannot replace a complete prior")
        point = candidate["estimate"] if candidate else None
        via_page = point if row["route"] in ("home", "linked", "repository") else None
        records.append(
            {
                **row,
                "partial": point,
                "automaticPartial": via_page or row["automatic"],
                "allPartial": point or row["allPrior"],
            }
        )
    if not TARGETS <= {r["host"] for r in records}:
        raise ValueError("Missing an identified gap")

    def checks(group):
        return {
            field: point_metrics(group, field)
            for field in ("cold", "automatic", "automaticPartial", "allPrior", "allPartial")
        }

    results = {v: checks([r for r in records if r["model"] == v]) for v in ("v34", "v36")}
    results["filing"] = checks([r for r in records if r["filing"]])
    results["v36Filing"] = checks([r for r in records if r["model"] == "v36" and r["filing"]])
    results["gaps"] = checks([r for r in records if r["host"] in TARGETS])
    return dict(month=CURRENT, preceding=BEFORE, partial=partial, rows=records, checks=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Original October responses by SHA-256")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = replay(load(INPUT), args.cache)
    if args.check:
        if result != load(RESULTS):
            parser.error("Outdated partial-prior replay")
    else:
        write_json(RESULTS, result)
    for group, metrics in result["checks"].items():
        print(group, metrics["automaticPartial"])
