"""Paired estimates for sites without PV history. Never used for live inference."""

import math

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.impute import SimpleImputer
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits

from .cn_benchmark import features, model
from .cn_common import root
from .cn_sectors import validate
from .cn_transfer import cold_features, regional_uncertainty
from .io import write_json
from .pv_ensemble import design, fit_pair, paired_interval, scores
from .signal_sources import PUBLIC, ROOT, STUDIES, load, populations

LINKS = ("harmonic", "pageRank")
SCALE = ("hosts", "entries")
SEARCH = ("search",)


def regions(rows):
    """Hold out a whole province, purging any shared parent domains as well."""
    for code in sorted({r["site"][:2] for r in rows}):
        test = [i for i, r in enumerate(rows) if r["site"].startswith(code)]
        parents = {root(rows[i]) for i in test}
        train = [i for i, r in enumerate(rows) if root(r) not in parents]
        if not train:
            raise ValueError("No independent training sites")
        yield np.asarray(train), np.asarray(test)


def extra(data, names):
    return np.log1p(np.asarray([[r.get(key, np.nan) for key in names] for r in data], float))


def previous_posts(rows, archive):
    def key(row):
        return row["site"], row["host"].removeprefix("www.")

    old = [r for r in archive if r["year"] == 2024]
    validate(old)
    by_site = {key(r): r["posts"] for r in old}
    return [by_site.get(key(r)) for r in rows]


def variants(base, data, posts=None, prior=None):
    links = extra(data, LINKS)
    if posts is None:
        size = extra(data, SCALE)
        search = extra(data, SEARCH)
        added = np.column_stack([links, size, search])
    else:
        added = links
    yield "base", base
    yield "presence", np.column_stack([base, np.isnan(added).astype(float)])
    yield "links", np.column_stack([base, links])
    if posts is None:
        yield "scale", np.column_stack([base, size])
        yield "maps", np.column_stack([base, size[:, 1]])
        yield "searchFlag", np.column_stack([base, np.isnan(search).astype(float)])
        yield "search", np.column_stack([base, search])
        yield "combined", np.column_stack([base, added])
    else:
        past = np.log1p(np.asarray(prior, dtype=float))
        yield "priorFlag", np.column_stack([base, np.isnan(past).astype(float)])
        yield "prior", np.column_stack([base, past])
        yield "priorLinks", np.column_stack([base, links, past])
        yield "posts", np.column_stack([base, np.log1p(posts)])
        yield "combined", np.column_stack([base, links, np.log1p(posts)])


def fit_split(x, y, train, test, china):
    # Statistics and indicators depend only on this fold's training features.
    fill = SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)
    a = fill.fit_transform(x[train])
    b = fill.transform(x[test])
    if china:
        linear = model("public").fit(a, y[train])
        trees = ExtraTreesRegressor(n_estimators=100, min_samples_leaf=5, random_state=42).fit(
            a, y[train]
        )
    else:
        linear, trees = fit_pair(a, y[train])
    return np.stack([linear.predict(b), trees.predict(b)])


def predict(plans, pv, folds, *, china=False):
    y = np.log(pv)
    result = {}
    ids = np.full(len(y), -1)
    for number, (train, test) in enumerate(folds):
        if len(np.intersect1d(train, test)) or np.any(ids[test] != -1):
            raise ValueError("Overlapping holdouts")
        ids[test] = number
    if np.any(ids < 0):
        raise ValueError("Missing holdout")
    for key, x in plans:
        outputs = np.empty((2, len(y)))
        for train, test in folds:
            outputs[:, test] = fit_split(x, y, train, test, china)
        if not np.all(np.isfinite(outputs)):
            raise ValueError("Non-finite prediction")
        result[key] = outputs.mean(axis=0)
        if key == "combined":
            result["linear"], result["trees"] = outputs
    return result, ids


def summary(pv, outputs, sites=None):
    errors = {k: np.abs(p - np.log(pv)) for k, p in outputs.items()}
    base = errors["base"]
    if sites:
        records = [
            dict(site=s, pv=n, **{key: math.exp(p[i]) for key, p in outputs.items()})
            for i, (s, n) in enumerate(zip(sites, pv, strict=True))
        ]
        intervals = regional_uncertainty(records, list(outputs))["ratioCI"]
    else:
        intervals = {k: paired_interval(base, v) for k, v in errors.items() if k != "base"}
    return {
        k: {**scores(e), "wins": int(np.sum(e < base)), "ratio95": intervals.get(k)}
        for k, e in errors.items()
    }


def fallback(outputs, available):
    # A post-hoc policy experiment. Missing topics can never move the baseline.
    outputs["fallback"] = np.where(available, outputs["search"], outputs["base"])


def stability(base, data, pv, available, subsets, initial):
    # Additional shuffles measure split sensitivity, not independent replications.
    keys = ("base", "searchFlag", "search", "fallback")
    runs = []
    for seed in (42, 7, 17, 2024, 2026):
        if seed == 42:
            outputs = initial
        else:
            plans = [(name, x) for name, x in variants(base, data) if name in keys]
            folds = list(KFold(5, shuffle=True, random_state=seed).split(base))
            outputs, _ = predict(plans, pv, folds)
            fallback(outputs, available)
        runs.append(
            dict(
                seed=seed,
                metrics={
                    part: {k: scores(np.abs(outputs[k][mask] - np.log(pv[mask]))) for k in keys}
                    for part, mask in subsets.items()
                },
            )
        )
    return runs


def group(hosts, data, base, pv, *, rows=None, mask=None, prior=None):
    china = rows is not None
    if china:
        validate(rows)
        folds = list(regions(rows))
        posts = [r["posts"] for r in rows]
    else:
        folds = list(KFold(5, shuffle=True, random_state=42).split(hosts))
        posts = None
    outputs, ids = predict(variants(base, data, posts, prior), pv, folds, china=china)
    subsets = {"all": np.ones(len(data), dtype=bool)}
    if china:
        subsets["previous"] = np.array([v is not None for v in prior])
        for k in ("portal", "department"):
            subsets[k] = np.array([r["kind"] == k for r in rows])
    else:
        subsets["withSearch"] = np.array(["search" in r for r in data])
        fallback(outputs, subsets["withSearch"])
        if mask is not None:
            subsets["sparse"] = mask
    metrics = {}
    for key, idx in subsets.items():
        select = np.flatnonzero(idx)
        sites = [rows[i]["site"] for i in select] if china else None
        metrics[key] = dict(
            n=len(select),
            coverage={
                name: sum(name in data[i] for i in select)
                for name in ("harmonic", "entries", "search")
            },
            methods=summary(pv[idx], {k: p[idx] for k, p in outputs.items()}, sites),
        )
    records = {}
    for i, h in enumerate(hosts):
        records[h] = dict(
            fold=int(ids[i]) + 1,
            pv=int(pv[i]),
            estimates={k: round(math.exp(p[i])) for k, p in outputs.items()},
        )
        if china:
            records[h].update(
                kind=rows[i]["kind"], posts=posts[i], prior=prior[i], name=rows[i]["name"]
            )
        if mask is not None:
            records[h]["sparse"] = bool(mask[i])
    result = dict(metrics=metrics, rows=records)
    if not china:
        result["repeats"] = stability(base, data, pv, subsets["withSearch"], subsets, outputs)
    return result


def run():
    cn, us = populations()
    info = load(STUDIES / "features.json")
    signals = load(ROOT / "data/china/signals.json")["ranks"]
    domains = us["rows"]
    hosts = [r["host"] for r in cn]
    if hosts != list(info["cn"]) or sorted(domains) != list(info["us"]):
        raise ValueError("Refresh public features for this cohort first")
    if not all(any("harmonic" in r for r in series.values()) for series in info.values()):
        raise ValueError("Empty link-graph join")
    public = np.array([features(r, signals)[:4] + cold_features(r, True) for r in cn])
    report = dict(
        cn=group(
            hosts,
            list(info["cn"].values()),
            public,
            np.array([r["pv"] for r in cn]),
            rows=cn,
            prior=previous_posts(cn, load(ROOT / "data/china/reports.json")),
        )
    )
    for key in ("us", "matched"):
        roots = sorted(d for d, r in domains.items() if key == "us" or r[-1])
        inputs = [domains[d][:3] + us["history"][d] for d in roots]
        if key == "matched":
            x = design(inputs)
            mask = None
        else:
            # The extended cohort admits sites outside CrUX. Zero means no listed origin.
            x = np.log1p(np.asarray(inputs, dtype=float) / [1, 1, 1, 1, 3])
            mask = np.array([not domains[d][-1] for d in roots])
        report[key] = group(
            roots,
            [info["us"][d] for d in roots],
            x,
            np.array([domains[d][4] for d in roots]),
            mask=mask,
        )
    original = load(PUBLIC / "pv-holdouts.json")["rows"]
    if {d: r["estimates"]["base"] for d, r in report["matched"]["rows"].items()} != {
        d: r[2] for d, r in original.items()
    }:
        raise ValueError("The original root holdouts must be reproduced exactly")
    return report


def browser_data(study, info):
    # Store one compact vector per site in method order for the interactive comparison.
    result = {}
    for key, group in study.items():
        methods = list(group["metrics"]["all"]["methods"])
        rows = {
            host: [
                row["pv"],
                row.get("kind", row.get("sparse")),
                row.get("posts"),
                row.get("prior"),
                *[row["estimates"][k] for k in methods],
            ]
            for host, row in group["rows"].items()
        }
        result[key] = dict(metrics=group["metrics"], methods=methods, rows=rows)
    return dict(
        study=result, features={h: v for series in info.values() for h, v in series.items() if v}
    )


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        study = run()
    write_json(STUDIES / "predictions.json", study)
    write_json(PUBLIC / "signal-study.json", browser_data(study, load(STUDIES / "features.json")))
