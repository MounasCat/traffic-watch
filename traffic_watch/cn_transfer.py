"""Separate cross-region cold starts from next-year predictions with known PV."""

from collections import defaultdict
from math import exp, log, log1p
from statistics import median

import numpy as np
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .cn_common import level, root, score
from .cn_sectors import OTHER, SECTORS, category

COLD = ("levelRidge", "sameLevel", "segmented", "transfer")
WARM = ("previous", "trend", "shared")
LABELS = [label for label, _ in SECTORS] + [OTHER]


def cold_features(r, transfer, *, include_sector=True):
    """No target-year statistics. The portal intercept and level offsets are separate."""
    tier = level(r["site"])
    features = [int(tier == i) for i in range(3)]
    if include_sector:
        label = category(r)
        features += [int(label == s) for s in LABELS]
    if transfer:
        portal = r.get("kind", "portal") == "portal"
        features += [3 * int(portal), *(0.5 * int(portal and tier == i) for i in range(3))]
    return features


def prior_sites(rows, targets, year):
    regions = {r["site"][:2] for r in targets}
    roots = {root(r) for r in targets}
    latest = {}
    for r in sorted(rows, key=lambda r: r["year"]):
        if r["year"] < year and r["site"][:2] not in regions and root(r) not in roots:
            latest[r["site"]] = r
    return list(latest.values())


def cold_start(rows, year):
    """Leave each province out of all historical training, one label per source site."""
    groups = defaultdict(list)
    for r in rows:
        if r["year"] == year and r.get("kind", "portal") == "department":
            groups[r["site"][:2]].append(r)
    result = []
    for batch in groups.values():
        train = prior_sites(rows, batch, year)
        dept = [r for r in train if r.get("kind", "portal") == "department"]
        if len(dept) < 20:
            continue
        outputs = []
        for r in batch:
            peers = [s for s in dept if level(s["site"]) == level(r["site"])]
            outputs.append(
                dict(
                    site=r["site"],
                    year=year,
                    pv=r["pv"],
                    sector=category(r),
                    sameLevel=median(s["pv"] for s in (peers or dept)),
                )
            )
        for label, inputs, shared in [
            ("levelRidge", dept, False),
            ("segmented", dept, False),
            ("transfer", train, True),
        ]:
            include_sector = label != "levelRidge"
            reg = Ridge(alpha=5.0).fit(
                [cold_features(s, shared, include_sector=include_sector) for s in inputs],
                [log(s["pv"]) for s in inputs],
            )
            pred = reg.predict(
                [cold_features(r, shared, include_sector=include_sector) for r in batch]
            )
            for output, value in zip(outputs, pred, strict=True):
                output[label] = round(exp(value), 3)
        result.extend(outputs)
    return result


def transitions(rows):
    """One forward step per continuous series, using attributes available at t-1."""
    history = {(r["site"], r["year"]): r for r in rows}
    for r in rows:
        prev = history.get((r["site"], r["year"] - 1))
        if prev is None or prev.get("kind", "portal") != r.get("kind", "portal"):
            continue
        # A site moving to a new host keeps its identifier, but its scope could change.
        if prev["host"].removeprefix("www.") != r["host"].removeprefix("www."):
            continue
        features = [
            log(prev["pv"]),
            log(prev["pv"] / prev["uv"]),
            log1p(prev["posts"] or 0),
            int(prev["posts"] is None),
            level(prev["site"]),
            int(prev.get("kind", "portal") == "portal"),
        ]
        yield r, prev, features


def forward(rows, year):
    samples = list(transitions(rows))
    train = [(r, p, x) for r, p, x in samples if r["year"] < year]
    test = [(r, p, x) for r, p, x in samples if r["year"] == year]
    if len(train) < 25 or not test:
        return []
    y = [log(r["pv"] / p["pv"]) for r, p, _ in train]
    # Learn a correction to a strong persistence baseline. Limit extrapolation.
    reg = make_pipeline(StandardScaler(), HuberRegressor(alpha=5.0, max_iter=500))
    reg.fit([x for _, _, x in train], y)
    delta = reg.predict([x for _, _, x in test])
    common = median(y)
    return [
        dict(
            site=r["site"],
            year=year,
            pv=r["pv"],
            sector=category(prev),
            previous=prev["pv"],
            trend=round(prev["pv"] * exp(common), 3),
            shared=round(prev["pv"] * exp(float(np.clip(d, -1, 1))), 3),
        )
        for (r, prev, _), d in zip(test, delta, strict=True)
    ]


def summarize(records, names):
    actual = np.array([r["pv"] for r in records])
    return {name: score(actual, np.array([r[name] for r in records])) for name in names}


def regional_uncertainty(records, names, repeats=2000):
    """Resample whole provinces, keeping all methods paired. No model refitting."""
    groups = defaultdict(list)
    for i, row in enumerate(records):
        groups[row["site"][:2]].append(i)
    errors = np.array([[abs(log(r[name] / r["pv"])) for name in names] for r in records])
    blocks = list(groups.values())
    if len(blocks) < 2:
        return {}
    draws = np.random.default_rng(42).integers(len(blocks), size=(repeats, len(blocks)))
    comparisons = []
    for draw in draws:
        ids = [i for group in draw for i in blocks[group]]
        medians = np.median(errors[ids], axis=0)
        comparisons.append(np.exp(medians[1:] - medians[0]))
    intervals = np.quantile(comparisons, [0.025, 0.975], axis=0)
    return {
        "regions": len(blocks),
        "baseline": names[0],
        "ratioCI": {
            name: limits.round(3).tolist()
            for name, limits in zip(names[1:], intervals.T, strict=True)
        },
    }


def compare_annual(rows):
    """Freeze the two target years. Each year has its own earlier training cutoff."""
    trials, metrics = {}, {"regionChecks": {}}
    for year in (2024, 2025):
        for task, predict, names in [("cold", cold_start, COLD), ("forward", forward, WARM)]:
            records = predict(rows, year)
            if records:
                key = task + str(year)
                trials[key] = records
                metrics[key] = summarize(records, names)
                metrics["regionChecks"][key] = regional_uncertainty(records, names)
    return metrics, trials
