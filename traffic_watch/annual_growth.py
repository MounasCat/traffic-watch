"""Estimate missing county PV from adjacent-year changes in other local reports."""

from collections import defaultdict
from math import exp, log
from statistics import median

from .cn_common import root
from .cn_sectors import validate
from .cn_transfer import regional_uncertainty, summarize, transitions
from .domestic import YEAR, band, host, radius
from .io import write_json
from .peer_calibration import fixed_references, neighborhood
from .signal_sources import PUBLIC, ROOT, STUDIES, load


def local_growth(previous, pairs):
    """The target supplies only last year's report. Each other root gets one vote."""
    city = neighborhood(previous)
    if not city or previous["kind"] != "portal":
        return None
    peers = {}
    areas = {previous["site"][:6]}
    for current, before in sorted(pairs, key=lambda pair: host(pair[0])):
        area = current["site"][:6]
        domain = root(current)
        if (
            current["year"] != previous["year"] + 1
            or current["kind"] != "portal"
            or neighborhood(current) != city
            or area in areas
            or domain == root(previous)
            or domain in peers
        ):
            continue
        areas.add(area)
        peers[domain] = (current, before)
    if len(peers) < 3:
        return None
    growth = median(log(r["pv"] / p["pv"]) for r, p in peers.values())
    return dict(
        estimate=round(previous["pv"] * exp(growth)),
        references=[host(r) for r, _ in peers.values()],
    )


def backtest(pairs, *, fixed):
    records = []
    for year, batch in pairs.items():
        selected = fixed_references([r for r, _ in batch]) if fixed else set()
        bank = [(r, p) for r, p in batch if not fixed or root(r) in selected]
        for r, p in batch:
            if root(r) in selected:
                continue
            result = local_growth(p, bank)
            if result:
                records.append(
                    dict(
                        year=year,
                        host=host(r),
                        site=r["site"],
                        pv=r["pv"],
                        baseline=p["pv"],
                        **result,
                    )
                )
    return records


def interval(rows, site, year, estimate):
    # The held-out region must not enter calibration, even as another site's reference.
    errors = [
        abs(log(r["pv"] / r["estimate"]))
        for r in rows
        if r["year"] == year and r["site"][:2] != site[:2]
    ]
    if len(errors) < 20:
        return None
    return dict(**band(estimate, radius(errors)), calibration=len(errors))


def metrics(rows):
    return dict(
        **summarize(rows, ["baseline", "estimate"]),
        paired=regional_uncertainty(rows, ["baseline", "estimate"]),
        cities=len({r["site"][:4] for r in rows}),
    )


def build(rows, forecasts):
    validate(rows)
    pairs = defaultdict(list)
    for r, p, _ in transitions(rows):
        if r["kind"] == "portal" and neighborhood(r) and 2022 <= r["year"] <= YEAR:
            pairs[r["year"]].append((r, p))
    trials = backtest(pairs, fixed=False)
    fixed = backtest(pairs, fixed=True)
    for r in trials:
        r.update(interval(trials, r["site"], r["year"], r["estimate"]) or {})
    recent = [r for r in trials if r["year"] == YEAR]
    summary = metrics(recent)
    summary["coverage"] = sum(r["lower"] <= r["pv"] <= r["upper"] for r in recent) / len(recent)
    sources = {host(r): r["url"] for r, _ in pairs[YEAR]}
    adjusted = {}
    for p in rows:
        key = host(p)
        f = forecasts.get(key)
        if not f or p["year"] != YEAR - 1 or f.get("site") != p["site"] or f["year"] != YEAR:
            continue
        if f["estimate"] != p["pv"]:
            raise ValueError("Changed baseline")
        result = local_growth(p, pairs[YEAR])
        if not result:
            continue
        bounds = interval(recent, p["site"], YEAR, result["estimate"])
        if bounds:
            adjusted[key] = dict(
                site=p["site"],
                year=YEAR,
                baseline=p["pv"],
                references=[dict(host=h, source=sources[h]) for h in result["references"]],
                **bounds,
            )
    return dict(summary=summary, forecasts=adjusted), dict(
        rotating=metrics(trials), fixed=metrics(fixed), rows=trials, fixedRows=fixed
    )


if __name__ == "__main__":
    output, study = build(
        load(ROOT / "data/china/reports.json"), load(PUBLIC / "domestic.json")["forecasts"]
    )
    write_json(PUBLIC / "annual-growth.json", output)
    write_json(STUDIES / "annual-growth.json", study)
    print(output["summary"], list(output["forecasts"]))
    print(study["rotating"], study["fixed"])
