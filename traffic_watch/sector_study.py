"""Visit conversion and a separate zero-traffic-input test on publisher domains."""

import math
from collections import Counter

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from .io import write_json
from .pv_ensemble import paired_interval, scores
from .signal_sources import PUBLIC, STUDIES, load

CZ_GROUPS = {
    "eshopy": "shop",
    "skolstvi": "education",
    "zpravodajstvi": "news",
    "magaziny": "news",
    "radia": "news",
    "komercni": "business",
    "prumysl": "business",
    "ekonomika-finance": "business",
    "veda-technika": "science",
    "auto-moto": "motor",
    "obce-mesta": "town",
}


def radius(residuals):
    """Split conformal order statistic for nominal 90% marginal coverage."""
    n = len(residuals)
    k = math.ceil(0.9 * (n + 1))
    if k > n or not np.all(np.isfinite(residuals)):
        raise ValueError("Insufficient calibration data")
    return float(np.sort(residuals)[k - 1])


def fit_converter(method, x, y):
    """Compact prediction rules. The target is log(pages per visit)."""
    center = float(np.median(y))
    result = dict(method=method, center=center)
    if method == "trend":
        mu = float(np.mean(x))
        slope = float((x - mu) @ (y - np.mean(y)) / (((x - mu) ** 2).sum() + 10))
        result.update(mean=mu, slope=slope, bias=float(np.median(y - slope * (x - mu))))
    if method == "bands":
        edges = np.unique(np.quantile(x, [0.25, 0.5, 0.75]))
        bins = np.searchsorted(edges, x, side="right")
        values = []
        for j in range(len(edges) + 1):
            obs = y[bins == j]
            values.append(
                float((len(obs) * np.median(obs) + 8 * center) / (len(obs) + 8))
                if len(obs)
                else center
            )
        result.update(edges=edges.tolist(), values=values)
    return result


def depth(rule, x):
    method = rule["method"]
    if method == "median":
        out = np.full(len(x), rule["center"])
    elif method == "trend":
        out = rule["bias"] + rule["slope"] * (x - rule["mean"])
    elif method == "bands":
        out = np.asarray(rule["values"])[np.searchsorted(rule["edges"], x, side="right")]
    else:
        raise ValueError("Unknown conversion method")
    return np.maximum(out, 0)


def learn(x, y, train, seed, *, cold):
    """Choose the method by inner CV. Never select on calibration or outer labels."""
    proper, cal = train_test_split(
        train, test_size=max(9, math.ceil(len(train) / 4)), random_state=seed
    )
    methods = ("ridge", "trees", "blend") if cold else ("median", "trend", "bands")
    fit = fit_public if cold else fit_converter
    apply = public_log if cold else depth
    loss = {m: 0.0 for m in methods}
    for a, b in KFold(4, shuffle=True, random_state=seed).split(proper):
        tr, te = proper[a], proper[b]
        for m in methods:
            pred = apply(fit(m, x[tr], y[tr]), x[te])
            loss[m] += float(np.abs(pred - y[te]).sum())
    method = min(loss, key=loss.get)
    rule = fit(method, x[proper], y[proper])
    q = radius(np.abs(apply(rule, x[cal]) - y[cal]))
    return rule, q, dict(method=method, fit=len(proper), calibration=len(cal))


def fit_public(method, x, y):
    rule = {}
    if method in ("ridge", "blend"):
        rule["ridge"] = make_pipeline(StandardScaler(), Ridge(alpha=5)).fit(x, y)
    if method in ("trees", "blend"):
        rule["trees"] = ExtraTreesRegressor(
            n_estimators=64, min_samples_leaf=4, random_state=42
        ).fit(x, y)
    return rule


def public_log(rule, x):
    return np.mean([m.predict(x) for m in rule.values()], axis=0)


def public_features(chrome, network):
    count, weight = chrome
    row = [count, weight, network["hosts"], network["harmonic"], network["pageRank"]]
    if min(row) <= 0:
        raise ValueError("Incomplete public signals")
    return np.log1p(row)


def us_transfer(seed):
    cohort = load(PUBLIC / "pv-cohort.json")
    features = load(STUDIES / "features.json")["us"]
    inputs = []
    for domain, row in cohort["rows"].items():
        if row[-1] and "harmonic" in features[domain]:
            inputs.append(
                (public_features([cohort["history"][domain][0], row[2]], features[domain]), row[4])
            )
    x = np.stack([r[0] for r in inputs])
    y = np.log([r[1] for r in inputs])
    rule, q, split = learn(x, y, np.arange(len(y)), seed, cold=True)
    return rule, q, split


def evaluate(rows, *, cold=False, seed=42):
    """All methods for each group predict the same five disjoint sets of sites."""
    if len(rows) < 30:
        raise ValueError("Not enough independent sites")
    actual = np.array([r["pv"] for r in rows])
    target = np.log(actual)
    n = len(rows)
    folds = []
    chosen = np.zeros(n)
    limits = np.zeros(n)
    ids = np.zeros(n, dtype=int)
    if cold:
        x = np.stack([public_features(r["chrome"], r["graph"]) for r in rows])
        y = target
        rule, q, origin = us_transfer(seed)
        reference = public_log(rule, x)
    else:
        x = np.log([r["visits"] for r in rows])
        y = target - x
        source = load(PUBLIC / "pv-model.json")["visits"]
        reference = x + source["weights"][0]
        q = source["radius"]
        origin = dict(method="median", fit=184)
    for fold, (train, test) in enumerate(KFold(5, shuffle=True, random_state=seed).split(rows), 1):
        local, limit, split = learn(x, y, train, seed + fold, cold=cold)
        chosen[test] = public_log(local, x[test]) if cold else x[test] + depth(local, x[test])
        ids[test] = fold
        limits[test] = limit
        folds.append(split)
    result = {}
    details = {}
    for name, pred, margin in [("transfer", reference, np.full(n, q)), ("local", chosen, limits)]:
        errors = np.abs(pred - target)
        lo = np.maximum(1, np.floor(np.exp(pred - margin))).astype(int)
        if not cold:
            lo = np.maximum(lo, [r["visits"] for r in rows])
        hi = np.ceil(np.exp(pred + margin)).astype(int)
        result[name] = dict(
            **scores(errors),
            covered=int(np.sum((actual >= lo) & (actual <= hi))),
            radiusFactor=round(float(np.exp(np.median(margin))), 3),
        )
        details[name] = np.column_stack([np.rint(np.exp(pred)), lo, hi]).astype(int)
    report = dict(
        n=n,
        methods=result,
        folds=folds,
        origin=origin,
        records={
            r["path"] if "path" in r else r["code"]: dict(
                fold=int(ids[i]), pv=r["pv"], **{k: v[i].tolist() for k, v in details.items()}
            )
            for i, r in enumerate(rows)
        },
    )
    if not cold:
        minimum = load(PUBLIC / "pv-model.json")["min"][3]
        supported = np.array([r["visits"] >= minimum for r in rows])
        if supported.any() and not supported.all():
            report["atLeastTen"] = {
                "n": int(np.sum(supported)),
                "transfer": scores(np.abs(reference[supported] - target[supported])),
                "local": scores(np.abs(chosen[supported] - target[supported])),
            }
    report["ratio95"] = paired_interval(np.abs(reference - target), np.abs(chosen - target))
    if len(report["records"]) != n:
        raise ValueError("Duplicate holdout")
    if not cold:
        rule, limit, split = learn(x, y, np.arange(n), 42, cold=False)
        visits = [r["visits"] for r in rows]
        report["converter"] = dict(
            **rule,
            radius=limit,
            min=min(visits),
            max=max(visits),
            fit=split["fit"],
            calibration=split["calibration"],
        )
    return report


def independent(rows):
    # Remove all overlapping brand scopes, including shared distribution hosts.
    parents = [{".".join(d.split(".")[-2:]) for d in r["domains"]} for r in rows]
    counts = Counter(h for group in parents for h in group)
    return [
        r
        for r, group in zip(rows, parents, strict=True)
        if group and all(counts[h] == 1 for h in group)
    ]


def run(data):
    fr = independent(data["fr"]["rows"])
    cases = [r for r in fr if len(r["domains"]) == 1 and "chrome" in r and "graph" in r]
    results = {"public": evaluate(cases, cold=True)}
    repeat = []
    for seed in (42, 7, 17, 2024, 2026):
        trial = results["public"] if seed == 42 else evaluate(cases, cold=True, seed=seed)
        repeat.append(dict(seed=seed, methods=trial["methods"]))
    results["public"]["splits"] = repeat
    for name in ("gp", "pro"):
        results[name] = evaluate([r for r in fr if r["sector"] == name])
    for name in sorted(set(CZ_GROUPS.values())):
        results[name] = evaluate([r for r in data["cz"]["rows"] if CZ_GROUPS[r["sector"]] == name])
    return results


def compact(data, results):
    published = [
        {k: r[k] for k in ("path", "name", "sector", "domains", "visits", "pv")}
        for r in data["fr"]["rows"]
    ]
    for r in published:
        for group, field in [("public", "blind"), (r["sector"], "known")]:
            row = results[group]["records"].get(r["path"])
            if row is not None:
                r[field] = row["local"]
    methods = {
        k: {key: group[key] for key in ("n", "methods", "folds", "origin", "ratio95")}
        for k, group in results.items()
    }
    return dict(
        start="2026-11-01",
        end="2026-11-30",
        published=published,
        methods=methods,
        converters={key: results[key]["converter"] for key in ("gp", "pro")},
    )


if __name__ == "__main__":
    data = load(STUDIES / "sectors.json")
    with threadpool_limits(limits=1):
        results = run(data)
    write_json(STUDIES / "sector-predictions.json", results)
    write_json(PUBLIC / "sectors.json", compact(data, results))
