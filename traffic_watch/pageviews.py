"""Estimate 30-day pageviews from independent signals, with root-level holdouts."""

import argparse
import csv
import gzip
import json
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
from sklearn.linear_model import HuberRegressor
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits

from .domain_study import records
from .io import write_json


def aggregate(rows, origins):
    """One target per registered domain. Keep incomplete domains as peers only."""
    totals = defaultdict(lambda: [0, 0])
    matched = set()
    for _, root, visits, pv, bucket, rank, links in rows:
        if not rank:
            continue
        totals[root][0] += visits
        totals[root][1] += pv
        if bucket and links:
            matched.add(root)
    return {
        root: [*origins[root], visits, views, root in matched]
        for root, (visits, views) in sorted(totals.items())
        if visits > 0 and views > 0
    }


def extract(directory, month, list_id, output):
    stamp, rows = records(directory, month, list_id)
    roots = {r[1] for r in rows if r[5]}
    features = {}
    with (directory / f"tranco-{list_id}.csv").open() as f:
        for rank, host in csv.reader(f):
            if int(rank) <= 50000 or host in roots:
                features[host] = [int(rank), 0, 0]
    with (directory / "majestic.csv").open() as f:
        for row in csv.DictReader(f):
            if row["Domain"] in features:
                features[row["Domain"]][1] = int(row["RefSubNets"])
    with gzip.open(directory / f"crux-{month}.csv.gz", "rt") as f:
        for row in csv.DictReader(f):
            host = urlsplit(row["origin"]).hostname
            while host and "." in host:
                if host in features:
                    features[host][2] += 1000000 / int(row["rank"])
                host = host.partition(".")[2]
    cohort = aggregate(rows, features)
    write_json(
        output / "pv-cohort.json",
        {
            "start": str(stamp - timedelta(days=30)),
            "end": str(stamp - timedelta(days=1)),
            "month": month,
            "listId": list_id,
            "rows": cohort,
        },
    )
    # Index by immutable list id + rank, never by live rank. Omit all DAP roots.
    signals = {
        rank: [links, weight]
        for host, (rank, links, weight) in features.items()
        if rank <= 50000 and links and weight and host not in roots
    }
    write_json(output / "pv-signals.json", {"listId": list_id, "rows": signals})


def fit(x, y, mode):
    if mode == "visits":
        return [float(np.median(y - np.log(x[:, 3])))]
    size = 1 if mode == "rank" else 3
    model = HuberRegressor(max_iter=600).fit(np.log1p(x[:, :size]), y)
    return [float(model.intercept_), *model.coef_.tolist()]


def predict(weights, x):
    if len(weights) == 1:
        return weights[0] + np.log(x[:, 3])
    return weights[0] + np.log1p(x[:, : len(weights) - 1]) @ weights[1:]


def residuals(x, y, mode):
    errors = np.empty(len(y))
    for train, test in KFold(5, shuffle=True, random_state=42).split(x):
        weights = fit(x[train], y[train], mode)
        errors[test] = np.abs(predict(weights, x[test]) - y[test])
    return errors


def radius(errors):
    return float(np.quantile(errors, 0.90, method="higher"))


def evaluate(x, mode):
    y = np.log(x[:, 4])
    errors = residuals(x, y, mode)
    # A test domain never contributes to its own calibration quantile.
    limits = np.empty(len(y))
    for train, test in KFold(5, shuffle=True, random_state=42).split(x):
        limits[test] = radius(residuals(x[train], y[train], mode))
    return {
        "weights": fit(x, y, mode),
        "radius": radius(errors),
        "median": round(float(np.exp(np.median(errors))), 2),
        "p90": round(float(np.exp(np.quantile(errors, 0.90))), 2),
        "within2": round(float(np.mean(errors <= np.log(2))), 4),
        "coverage": round(float(np.mean(errors <= limits)), 4),
    }


def train(output):
    cohort = json.loads((output / "pv-cohort.json").read_text())
    rows = cohort.pop("rows")
    x = np.array([row[:-1] for row in rows.values() if row[-1]], dtype=float)
    if len(x) < 100 or not np.all(np.isfinite(x) & (x > 0)):
        raise ValueError("Need at least 100 complete, positive root-domain records")
    with threadpool_limits(limits=2):
        models = {m: evaluate(x, m) for m in ("rank", "public", "visits")}
    result = {
        **cohort,
        "n": len(x),
        "min": x.min(axis=0).tolist(),
        "max": x.max(axis=0).tolist(),
        **models,
    }
    write_json(output / "pv-model.json", result)
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--directory", type=Path)
    parser.add_argument("--month")
    parser.add_argument("--list-id")
    args = parser.parse_args()
    if args.directory:
        if not (args.month and args.list_id):
            parser.error("Supply the matching CrUX month and Tranco list ID")
        extract(args.directory, args.month, args.list_id, args.output)
    train(args.output)
