"""Separate earlier-year projections and same-year, province-held-out portal estimates."""

from collections import defaultdict
from math import ceil, exp, floor, log
from statistics import median

import numpy as np
from sklearn.linear_model import Ridge

from .cn_common import level, root, score
from .cn_reports import government
from .cn_sectors import validate
from .cn_transfer import regional_uncertainty, summarize, transitions
from .io import write_json
from .signal_sources import PUBLIC, ROOT, STUDIES, load
from .signal_study import regions

YEAR = 2025


def host(row):
    return row["host"].removeprefix("www.")


def radius(errors):
    """Empirical multiplicative band. Do not claim exchangeability across years or regions."""
    n = len(errors)
    if n < 20:
        raise ValueError("Insufficient calibration cases")
    return exp(sorted(errors)[ceil(0.9 * (n + 1)) - 1])


def band(estimate, factor):
    return dict(
        estimate=round(estimate),
        lower=max(1, floor(estimate / factor)),
        upper=ceil(estimate * factor),
    )


def summary(rows):
    result = summarize(rows, ["baseline", "estimate"])
    result["coverage"] = round(
        sum(r["lower"] <= r["pv"] <= r["upper"] for r in rows) / len(rows), 4
    )
    result["paired"] = regional_uncertainty(rows, ["baseline", "estimate"])
    if "rankOnly" in rows[0]:
        result.update(summarize(rows, ["rankOnly"]))
        result["againstRank"] = regional_uncertainty(rows, ["rankOnly", "estimate"])
    return result


def annual(rows):
    """Persistence and a competing pooled drift learned only from prior transitions."""
    changes = defaultdict(list)
    for r, prev, _ in transitions(rows):
        changes[r["year"], r["kind"]].append((r, prev))

    holdouts = []
    stats = {}
    projections = {}
    latest = {}
    for r in sorted(rows, key=lambda r: r["year"]):
        latest[host(r)] = r
    for kind in ("portal", "department"):
        for year in range(YEAR - 3, YEAR + 2):
            previous = changes[year - 1, kind]
            deltas = [log(r["pv"] / p["pv"]) for r, p in previous]
            factor = radius([abs(x) for x in deltas])
            drift = exp(median(deltas))
            if year <= YEAR:
                batch = [
                    dict(
                        year=year,
                        group=kind,
                        host=host(r),
                        site=r["site"],
                        pv=r["pv"],
                        baseline=round(p["pv"] * drift),
                        **band(p["pv"], factor),
                    )
                    for r, p in changes[year, kind]
                ]
                stats[f"{kind}{year}"] = summary(batch)
                holdouts.extend(batch)
            if year >= YEAR:
                for key, r in latest.items():
                    if r["year"] == year - 1 and r["kind"] == kind:
                        projections[key] = dict(
                            year=year,
                            group=kind,
                            site=r["site"],
                            check=f"{kind}{year - 1}",
                            calibration=len(previous),
                            **band(r["pv"], factor),
                        )
    return projections, stats, holdouts


def tier(row):
    return "city" if level(row["site"]) == 1 else "county"


def features(row):
    return [log(row["harmonic"]), log(row["pageRank"]), level(row["site"]) - 1]


def fit(rows):
    return Ridge(alpha=3).fit([features(r) for r in rows], [log(r["pv"]) for r in rows])


def calibrate(train):
    """Nested validation. Neither weights nor interval widths see the outer province."""
    errors = defaultdict(list)
    for tr, te in regions(train):
        model = fit([train[i] for i in tr])
        pred = model.predict([features(train[i]) for i in te])
        for i, y in zip(te, pred, strict=True):
            r = train[i]
            errors[tier(r)].append(abs(y - log(r["pv"])))
    return {k: (radius(v), len(v)) for k, v in errors.items()}


def supported(train, row):
    peers = [r for r in train if tier(r) == tier(row)]
    return bool(peers) and all(
        min(r[key] for r in peers) <= row[key] <= max(r[key] for r in peers)
        for key in ("harmonic", "pageRank")
    )


def portal_study(rows, network, directory):
    labeled = [
        dict(r, **network[r["host"]])
        for r in rows
        if r["year"] == YEAR
        and r["kind"] == "portal"
        and level(r["site"])
        and network.get(r["host"])
    ]
    # Never use directory metadata to select the training or validation sample.
    known = {host(r) for r in rows if r["year"] >= YEAR - 1}
    used = {r["site"][:6] for r in rows if r["year"] >= YEAR - 1 and r["kind"] == "portal"}
    candidates = []
    for key, code in directory["portals"].items():
        ranks = directory["ranks"].get(key)
        if key not in known and code.ljust(6, "0") not in used and ranks:
            candidates.append(dict(host=key, site=code.ljust(10, "0"), **ranks))

    holdouts = []
    predictions = {}
    groups = defaultdict(list)
    # Keep directory-only sites out of *all* validation decisions, including parent purges.
    for r in labeled + candidates:
        groups[r["site"][:2], "pv" in r].append(r)
    for (group, _), batch in groups.items():
        parents = {root(r) for r in batch}
        train = [r for r in labeled if r["site"][:2] != group and root(r) not in parents]
        model = fit(train)
        factors = calibrate(train)
        values = model.predict([features(r) for r in batch])
        single = Ridge(alpha=3).fit(
            [[log(r["harmonic"])] for r in train], [log(r["pv"]) for r in train]
        )
        for r, value in zip(batch, values, strict=True):
            kind = tier(r)
            factor, n = factors[kind]
            result = dict(year=YEAR, group=kind, **band(exp(value), factor))
            allowed = supported(train, r)
            if "pv" in r:
                baseline = exp(median(log(s["pv"]) for s in train if tier(s) == kind))
                holdouts.append(
                    dict(
                        host=host(r),
                        site=r["site"],
                        pv=r["pv"],
                        baseline=round(baseline),
                        rankOnly=round(exp(single.predict([[log(r["harmonic"])]])[0])),
                        supported=allowed,
                        **result,
                    )
                )
            elif allowed:
                predictions[r["host"]] = dict(
                    check=kind,
                    calibration=n,
                    harmonic=r["harmonic"],
                    pageRank=r["pageRank"],
                    **result,
                )
    stats = {"all": summary(holdouts)}
    for kind in ("city", "county"):
        eligible = [r for r in holdouts if r["group"] == kind and r["supported"]]
        stats[kind] = summary(eligible)
    stats["eligible"] = summary([r for r in holdouts if r["supported"]])
    return predictions, stats, holdouts, len(candidates)


def build():
    rows = load(ROOT / "data/china/reports.json")
    validate(rows)
    directory = load(STUDIES / "directory.json")
    network = load(STUDIES / "features.json")["cn"]
    if max(r["year"] for r in rows) != YEAR:
        raise ValueError("Review annual cutoff and network vintage")
    warm, years, history = annual(rows)
    cold, stats, portals, candidates = portal_study(rows, network, directory)
    if warm.keys() & cold.keys():
        raise ValueError("Overlapping forecasts")
    return dict(
        date=directory["date"],
        catalog=directory["catalog"],
        forecasts=warm | cold,
        checks=years | stats,
        candidates=candidates,
    ), history + portals


def attach_disclosures(public, additional):
    """Score new disclosures once, then remove superseded estimates from lookup data."""
    base = load(ROOT / "data/china/reports.json")
    validate(base + additional)
    remaining = public["forecasts"].copy()
    checked = []
    for r in additional:
        if (
            r["year"] != YEAR
            or not government(r["url"])
            or r["kind"] != "portal"
            or len(r["sha256"]) != 64
        ):
            raise ValueError("Unverified supplemental report")
        prediction = remaining.pop(host(r), None)
        if prediction:
            if (
                prediction.get("site")
                or prediction["year"] != YEAR
                or prediction["group"] != tier(r)
            ):
                raise ValueError("Wrong vintage or scope")
            checked.append(
                dict(
                    host=host(r),
                    url=r["url"],
                    pv=r["pv"],
                    name=r["name"],
                    **{k: prediction[k] for k in ("group", "lower", "estimate", "upper")},
                )
            )
    public["forecasts"] = remaining
    metrics = score(
        np.array([r["pv"] for r in checked]), np.array([r["estimate"] for r in checked])
    )
    return dict(
        total=len(additional),
        rows=checked,
        metrics=metrics,
        hits=sum(r["lower"] <= r["pv"] <= r["upper"] for r in checked),
    )


def main():
    public, trials = build()
    extra = load(PUBLIC / "cn-supplement.json")
    field = attach_disclosures(public, extra)
    write_json(STUDIES / "domestic-holdouts.json", trials)
    write_json(PUBLIC / "domestic-checks.json", public.pop("checks"))
    write_json(PUBLIC / "domestic-field.json", field)
    write_json(PUBLIC / "domestic.json", public)
    print(len(public["catalog"]), len(public["forecasts"]), len(trials), field["metrics"])


if __name__ == "__main__":
    main()
