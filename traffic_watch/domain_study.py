"""Build a dated public DAP warehouse and domain-isolated visit benchmarks."""

import argparse
import csv
import gzip
import json
import os
import re
from datetime import date, timedelta
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from threadpoolctl import threadpool_limits

from .io import staged_file, write_json

DAP = "https://analytics.usa.gov/data/live/top-100000-domains-30-days.json"
FEDERAL = "https://raw.githubusercontent.com/cisagov/dotgov-data/main/current-federal.csv"
MAJESTIC = "https://downloads.majestic.com/majestic_million.csv"
CRUX = "https://raw.githubusercontent.com/zakird/crux-top-lists/main/data/global/{}.csv.gz"


def download(path, url):
    if not path.exists():
        with urlopen(
            Request(url, headers={"User-Agent": "TrafficWatch/10 research"}), timeout=100
        ) as response:
            with staged_file(path) as temp:
                temp.write_bytes(response.read())
    return path


def records(directory, month, list_id):
    raw = json.loads(download(directory / "dap.json", DAP).read_text())
    stamp = date.fromisoformat(raw["taken_at"][:10])
    with download(directory / "federal.csv", FEDERAL).open(encoding="utf-8-sig") as f:
        domains = {row["Domain name"].lower() for row in csv.DictReader(f)}
    labels = {}
    for row in raw["data"]:
        host = row["hostname"].lower()
        root = ".".join(host.split(".")[-2:])
        if root not in domains or not re.fullmatch(r"[a-z0-9.-]+", host):
            continue
        visits, pv = int(row["visits"]), int(row["pageviews"])
        if visits >= 0 and pv >= 0:
            labels[host] = (root, visits, pv)
    ranks = {}
    with download(
        directory / f"tranco-{list_id}.csv", f"https://tranco-list.eu/download/{list_id}/1000000"
    ).open() as f:
        for rank, host in csv.reader(f):
            if host in domains:
                ranks[host] = int(rank)
    links = {}
    with download(directory / "majestic.csv", MAJESTIC).open() as f:
        for row in csv.reader(f):
            if row[2] in domains:
                links[row[2]] = int(row[4])
    origins = {}
    with gzip.open(download(directory / f"crux-{month}.csv.gz", CRUX.format(month)), "rt") as f:
        for row in csv.DictReader(f):
            host = row["origin"].removeprefix("https://")
            if host in labels:
                origins[host] = int(row["rank"])
    result = []
    for host, (root, visits, pv) in sorted(labels.items()):
        result.append((host, root, visits, pv, origins.get(host), ranks.get(root), links.get(root)))
    return stamp, result


def benchmark(rows, with_pv):
    # Groups keep the root and all its subdomains together, including during interval calibration.
    x = np.array(
        [
            [bucket, rank, links, host.count("."), len(host)] + ([pv] if with_pv else [])
            for host, _, _, pv, bucket, rank, links in rows
        ],
        dtype=float,
    )
    x = np.log1p(x)
    groups = np.array([row[1] for row in rows])
    y = np.log1p([row[2] for row in rows])
    offset = x[:, -1] if with_pv else np.zeros_like(y)
    estimates = {}
    errors, covered = [], []
    for train, test in GroupKFold(5).split(x, groups=groups):
        fit, cal = next(
            GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42).split(
                x[train], groups=groups[train]
            )
        )
        fit, cal = train[fit], train[cal]
        model = HistGradientBoostingRegressor(
            loss="absolute_error",
            max_leaf_nodes=7,
            max_iter=80,
            early_stopping=False,
            random_state=42,
        ).fit(x[fit], y[fit] - offset[fit])
        radius = np.quantile(
            np.abs(model.predict(x[cal]) + offset[cal] - y[cal]), 0.9, method="higher"
        )
        predictions = model.predict(x[test]) + offset[test]
        errors.extend(np.abs(predictions - y[test]))
        covered.extend(np.abs(predictions - y[test]) <= radius)
        for i, pred in zip(test, predictions, strict=True):
            estimates[rows[i][0]] = [
                max(0, round(float(np.expm1(v)))) for v in (pred, pred - radius, pred + radius)
            ]
    return {
        "medianFactor": round(float(np.exp(np.median(errors))), 2),
        "coverage": round(float(np.mean(covered)), 4),
    }, estimates


def build(directory, month, list_id, destination):
    from pyspark.sql import SparkSession

    stamp, rows = records(directory, month, list_id)
    sample = [row for row in rows if row[4] is not None and row[2] > 0 and row[3] > 0]
    if len(sample) < 100 or len({r[1] for r in sample}) < 30:
        raise ValueError("Insufficient matched DAP and CrUX records")
    with threadpool_limits(limits=2):
        proxy, _ = benchmark(sample, False)
        metrics, estimates = benchmark(sample, True)
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    spark = SparkSession.builder.master("local[2]").appName("Traffic Watch DAP").getOrCreate()
    try:
        path = directory.parent / "warehouse" / f"snapshot={stamp}"
        frame = spark.createDataFrame(
            rows,
            "host string, root string, visits long, pageviews long, crux long, tranco long, subnets long",
        )
        frame.coalesce(1).write.mode("overwrite").parquet(str(path))
        saved = spark.read.parquet(str(path)).collect()
        if len(saved) != len(rows):
            raise ValueError("Parquet count mismatch")
    finally:
        spark.stop()
    result = {
        "source": DAP,
        "start": str(stamp - timedelta(days=30)),
        "end": str(stamp - timedelta(days=1)),
        "month": month,
        "listId": list_id,
        "proxy": proxy,
        "model": metrics,
        "samples": len(sample),
        "groups": len({r[1] for r in sample}),
    }
    print(result, len(rows))
    result["hosts"] = {
        r.host: [r.visits, r.pageviews, *estimates.get(r.host, [])]
        for r in sorted(saved, key=lambda r: r.host)
    }
    write_json(destination, result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("month")
    parser.add_argument("list_id")
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    build(args.directory, args.month, args.list_id, args.destination)
