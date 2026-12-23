"""Verify earlier counters and replay frozen URL forecasts without extending a fit."""

import argparse
from collections import Counter
from datetime import timedelta
from pathlib import Path

import numpy as np

from .cn_months import TZ, period, previous_case, summary, verify_part
from .io import write_json
from .reach import score
from .signal_sources import PUBLIC, STUDIES, load

INPUT = STUDIES / "cn-history.json"
RESULTS = STUDIES / "cn-history-results.json"
OUTPUT = PUBLIC / "cn-history.json"


def registry():
    """Reuse the exact domains, public links and trackers pinned in earlier studies."""
    sites = {}
    for source in ("cn-months", "cn-external", "cn-extra-months"):
        for host, site in load(STUDIES / f"{source}.json")["sites"].items():
            if host in sites:
                old = sites[host]
                if (
                    old["tracker"] != site["tracker"]
                    or old["share"] != site["share"]
                    or set(old["source"]) != set(site["source"])
                    or old["months"].keys() & site["months"].keys()
                ):
                    raise ValueError("Inconsistent counter or duplicate month")
                old["months"].update(site["months"])
            else:
                sites[host] = site
    return sites


def validate(data, sites, cache=None):
    """Only single-host backfills are allowed. A partial host set would undercount PV."""
    if data["timezone"] != TZ.key or data["retrieved"] != "2026-12-23":
        raise ValueError("Unexpected snapshot or time zone")
    seen = set()
    months = {}
    for row in data["observations"]:
        h, m = row["host"], row["month"]
        if h not in sites or list(sites[h]["source"]) != [h]:
            raise ValueError("Expected an exact single-host counter")
        site = sites[h]
        if m >= min(site["months"]) or (h, m) in seen:
            raise ValueError("Expected a distinct month before the previous series")
        seen.add((h, m))
        part = {k: v for k, v in row.items() if k not in ("host", "month")}
        if (
            set(part) != {"stats", "daily", "days", "visits", "seconds", "pageviews"}
            or type(part["pageviews"]) is not int
            or any(set(part[k]) != {"url", "sha256"} for k in ("stats", "daily"))
        ):
            raise ValueError("Invalid aggregate or response reference")
        verify_part(site, h, m, part, cache)
        months.setdefault(h, {})[m] = dict(pageviews=part["pageviews"], hosts={h: part})
    if not months:
        raise ValueError("No additional evidence")
    return months


def frozen_predictions():
    # V26 tested a candidate but kept the baseline. The development replay uses
    # the deployed structural model with the target site left out of the fit.
    predictions = {}
    for source, case, field, cohort in [
        ("cn-months", "structure", "estimate", "development"),
        ("cn-external", "external", "baseline", "external"),
    ]:
        for row in load(PUBLIC / f"{source}.json")["cases"][case]:
            if row["support"] != "structure":
                continue
            if row["host"] in predictions or row["month"] != "2026-11":
                raise ValueError("Ambiguous frozen prediction")
            predictions[row["host"]] = dict(
                cohort=cohort, estimate=row[field], low=row["low"], high=row["high"]
            )
    return predictions


def metrics(rows):
    errors = np.abs(np.log([r["estimate"] / r["actual"] for r in rows]))
    return dict(
        count=len(rows),
        sites=len({r["host"] for r in rows}),
        hits=sum(
            5 * max(r["estimate"], r["actual"]) < 9 * min(r["estimate"], r["actual"]) for r in rows
        ),
        inInterval=sum(r["low"] <= r["actual"] <= r["high"] for r in rows),
        worst=round(float(np.exp(errors.max())), 4),
        **score(errors),
    )


def replay(sites, additions):
    predictions = frozen_predictions()
    trials, previous, excluded = [], [], {}
    for host, rows in sorted(additions.items()):
        site = sites[host]
        extended = dict(site, months=rows | site["months"])
        for m, row in sorted(rows.items()):
            if host in predictions:
                trials.append(
                    dict(host=host, month=m, actual=row["pageviews"], **predictions[host])
                )
            else:
                excluded.setdefault(host, []).append(m)

            # Include only new transitions, even when the next month was already
            # in the original archive. Never bridge a gap in the calendar.
            start, days = period(m)
            after = (start + timedelta(days=days)).strftime("%Y-%m")
            if after in extended["months"]:
                previous.append(previous_case(host, extended, after))
    checks = {
        cohort: metrics(group)
        for cohort in ("development", "external")
        if (group := [r for r in trials if r["cohort"] == cohort])
    }
    if previous:
        checks["previous"] = summary(previous)
    return dict(checks=checks, frozen=trials, excluded=excluded, previous=previous)


def build(cache=None):
    sites = registry()
    additions = validate(load(INPUT), sites, cache)
    published = {}
    for source in ("cn-months", "cn-external", "cn-extra-months"):
        for r in load(PUBLIC / f"{source}.json")["rows"]:
            published.setdefault(r["host"], r)
    rows = []
    for h, records in sorted(additions.items()):
        original = published[h]
        if original["hosts"] != [h] or original["url"] != sites[h]["share"]:
            raise ValueError("Source mismatch in published counter")
        for m, row in sorted(records.items()):
            pv = row["pageviews"]
            rows.append(
                dict(
                    original,
                    period=m,
                    monthlyPv=pv,
                    value=f"{pv:,}",
                    quote=f"{h} {pv:,}。北京时间逐日合计与完整自然月统计一致。",
                )
            )
    return dict(rows=rows), replay(sites, additions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Optional SHA-256 named counter responses")
    parser.add_argument("--check", action="store_true", help="Compare both published artifacts")
    args = parser.parse_args()
    facts, results = build(args.cache)
    for path, artifact in [(OUTPUT, facts), (RESULTS, results)]:
        if args.check:
            if artifact != load(path):
                parser.error(f"Artifact does not match {path.name}")
        else:
            write_json(path, artifact)
    print(Counter(r["host"] for r in facts["rows"]))
    print(results["checks"])
