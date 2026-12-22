"""Compare annual PV estimators on identical folds and backtest lagged forecasts."""

import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import HuberRegressor
from sklearn.model_selection import GroupKFold, LeaveOneGroupOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from .cn_common import level, root, score
from .cn_sectors import category, validate
from .cn_transfer import compare_annual
from .io import write_json


def signals_of(row, signals):
    ranks, chrome = signals.get(row["host"].removeprefix("www."), [[], []])
    observed = [v for v in ranks if v]
    buckets = [v for v in chrome if v]
    return [
        statistics.median(observed) if observed else None,
        len(observed),
        min(buckets) if buckets else None,
        len(buckets),
    ]


def features(row, signals):
    rank, n, bucket, k = signals_of(row, signals)
    return [np.log(rank or 1000001), n, np.log(bucket or 1000001), k, level(row["site"])]


def model(name):
    """Build a fresh estimator for a single training fold."""
    if name == "forest":
        return RandomForestRegressor(n_estimators=80, min_samples_leaf=3, random_state=42, n_jobs=1)
    if name == "xgb":
        from xgboost import XGBRegressor

        return XGBRegressor(
            n_estimators=50, max_depth=2, learning_rate=0.055, n_jobs=1, random_state=42
        )
    if name == "hist":
        # These folds can have fewer than 42 sites. Keep all training rows
        # and use a fixed tree budget instead of a validation split.
        return HistGradientBoostingRegressor(
            max_iter=50,
            max_leaf_nodes=5,
            min_samples_leaf=4,
            learning_rate=0.055,
            random_state=42,
            early_stopping=False,
        )
    if name == "cat":
        from catboost import CatBoostRegressor

        return CatBoostRegressor(
            iterations=50,
            depth=3,
            learning_rate=0.055,
            random_seed=42,
            thread_count=1,
            verbose=False,
            allow_writing_files=False,
        )
    if name in {"rank", "public", "posts"}:
        return make_pipeline(StandardScaler(), HuberRegressor(max_iter=800, alpha=0.1))
    raise ValueError(f"Unknown annual benchmark model: {name}")


def folds(rows, regional):
    group = [r["site"][:2] if regional else root(r) for r in rows]
    if len(set(group)) < 3:
        raise ValueError("Too few groups")
    splitter = LeaveOneGroupOut() if regional or len(rows) <= 60 else GroupKFold(5)
    return list(splitter.split(rows, groups=group))


def compare(rows, signals, regional, full):
    x = np.array([features(r, signals) for r in rows])
    pv = np.array([r["pv"] for r in rows])
    y = np.log(pv)
    plans = {"rank": x[:, :1], "public": x, "forest": x}
    if full:
        plans.update(xgb=x, hist=x, cat=x)
    if all(r["posts"] for r in rows):
        plans["posts"] = np.column_stack([x, np.log([r["posts"] for r in rows])])
    result = {}
    split = folds(rows, regional)
    for name, data in plans.items():
        pred = np.full(len(y), np.nan)
        for train, test in split:
            reg = model(name).fit(data[train], y[train])
            # Clamp to the training PV range only, never to the held-out labels.
            pred[test] = np.clip(reg.predict(data[test]), y[train].min(), y[train].max())
        if not np.all(np.isfinite(pred)):
            raise ValueError("Invalid prediction")
        result[name] = np.exp(pred)
    return pv, result


def temporal(rows):
    history = defaultdict(dict)
    for row in rows:
        history[row["site"]][row["year"]] = row
    by_year = defaultdict(list)
    for site, years in history.items():
        for year, cur in years.items():
            if year - 1 not in years:
                continue
            prev = years[year - 1]
            earlier = [r["pv"] for y, r in years.items() if y < year]
            by_year[year].append(
                (
                    site,
                    cur["pv"],
                    prev["pv"],
                    statistics.mean(earlier),
                    level(site),
                    prev["posts"] or 0,
                )
            )
    records = []
    for year in sorted(by_year):
        past = [entry for y, items in by_year.items() if y < year for entry in items]
        if len(past) < 15:
            continue

        def xy(batch):
            return np.array(
                [[np.log(e[2]), np.log(e[3]), e[4], np.log1p(e[5])] for e in batch]
            ), np.log([e[1] / e[2] for e in batch])

        x, y = xy(past)
        future = by_year[year]
        predictions = model("public").fit(x, y).predict(xy(future)[0])
        for (site, pv, prev, avg, _, _), delta in zip(future, predictions, strict=True):
            records.append(
                dict(
                    site=site,
                    year=year,
                    pv=pv,
                    previous=prev,
                    average=avg,
                    lag=prev * float(np.exp(np.clip(delta, -1, 1))),
                )
            )
    return records


def paired(actual, baseline, candidate):
    """Resample the matched website errors together. Descriptive, not a test of independence."""
    a = np.abs(np.log(baseline / actual))
    b = np.abs(np.log(candidate / actual))
    ix = np.random.default_rng(42).integers(0, len(a), size=(5000, len(a)))
    ratios = np.exp(np.median(b[ix], axis=1) - np.median(a[ix], axis=1))
    return {
        "wins": int((b < a).sum()),
        "ties": int((a == b).sum()),
        "ratioCI": np.quantile(ratios, [0.025, 0.975]).round(3).tolist(),
    }


def evaluate(rows, signals, full):
    current = [r for r in rows if r["year"] == 2025]
    ranked = [r for r in current if signals_of(r, signals)[1] >= 6]
    out = dict(
        count=len(rows),
        sites=len({r["site"] for r in rows}),
        regions=len({r["site"][:2] for r in rows}),
        yearCount=len(current),
        matched=len(ranked),
        chrome=sum(signals_of(r, signals)[3] > 0 for r in current),
    )
    trials = {}
    for group, sample in [("ranked", ranked), ("all", current)]:
        for region in [False, True]:
            key = group + ("Region" if region else "Site")
            pv, pred = compare(sample, signals, region, full)
            out[key] = {name: score(pv, p) for name, p in pred.items()}
            if key == "rankedSite":
                out["paired"] = paired(pv, pred["rank"], pred["public"])
            trials[key] = [
                dict(
                    site=row["site"],
                    year=2025,
                    pv=row["pv"],
                    **{name: round(pred[name][i], 3) for name in pred},
                )
                for i, row in enumerate(sample)
            ]
    records = temporal(rows)
    if records:
        actual = np.array([r["pv"] for r in records])
        out["history"] = {
            name: score(actual, np.array([r[name] for r in records]))
            for name in ("previous", "average", "lag")
        }
        out["years"] = sorted({r["year"] for r in records})
        trials["history"] = records
    return out, trials


def build(directory, destination, full):
    rows = json.loads((directory / "reports.json").read_text())
    signals = json.loads((directory / "signals.json").read_text())["ranks"]
    validate(rows)
    portals = [r for r in rows if r.get("kind", "portal") == "portal"]
    with threadpool_limits(limits=1):
        result, trials = evaluate(portals, signals, full)
        metrics, extended = compare_annual(rows)
    trials.update(extended)
    result.update(metrics)
    result.update(
        portalCount=len(portals),
        portalSites=len({r["site"] for r in portals}),
        count=len(rows),
        sites=len({r["site"] for r in rows}),
        regions=len({r["site"][:2] for r in rows}),
    )
    print(json.dumps(result, ensure_ascii=False, indent=1))
    write_json(directory / "holdouts.json", trials)
    write_json(destination / "cn-metrics.json", result)
    by_host = defaultdict(list)
    predictions = {r["site"]: r for r in trials["rankedSite"]}
    matched = {r["site"]: r for r in rows if r["year"] == 2025 and r["site"] in predictions}
    write_json(
        destination / "cn-check.json",
        [
            dict(
                name=matched[s]["name"],
                host=matched[s]["host"],
                pv=r["pv"],
                rank=round(r["rank"]),
                public=round(r["public"]),
                months=signals_of(matched[s], signals)[1],
            )
            for s, r in predictions.items()
        ],
    )
    write_json(directory / "sources.json", sorted({row["url"] for row in rows}))
    with (directory / "annual.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "年度",
                "网站标识码",
                "网站",
                "主机",
                "年度PV",
                "独立用户访问总量",
                "发布量",
                "Tranco月末中位数",
                "Tranco覆盖月份",
                "CrUX最佳分组",
                "CrUX覆盖月份",
                "官方年报",
                "SHA256",
                "网站类别",
            ]
        )
        for r in rows:
            m = signals_of(r, signals) if r["year"] == 2025 else [None] * 4
            fields = [r[k] for k in ("year", "site", "name", "host", "pv", "uv", "posts")]
            writer.writerow([*fields, *m, r["url"], r["sha256"], category(r)])
            by_host[r["host"]].append(
                [r[k] for k in ("year", "pv", "uv", "posts", "url", "site", "name")] + [category(r)]
            )
    write_json(destination / "cn-portals.json", by_host)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("--full", action="store_true")
    a = p.parse_args()
    build(a.directory, a.destination, a.full)
