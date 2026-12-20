"""Root-isolated pageview estimates using three consecutive CrUX snapshots."""

import csv
import gzip
import math
from collections import defaultdict
from datetime import date, timedelta

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.linear_model import HuberRegressor
from sklearn.model_selection import KFold

from .domain_study import CRUX, download

COVERAGE = 100_000
SEEDS = (42, 7, 17, 2024, 2026, 1, 11, 123, 12, 75)


def months_ending(month):
    cursor = date.fromisoformat(month + "01")
    months = []
    for _ in range(3):
        months.append(cursor.strftime("%Y%m"))
        cursor = cursor.replace(day=1) - timedelta(days=1)
    return months[::-1]


def chrome_features(directory, month, domains):
    """Count origins and sum inverse rank tiers, without using DAP participation."""
    stats = defaultdict(lambda: [0, 0, 0])
    for label in months_ending(month):
        path = download(directory / f"crux-{label}.csv.gz", CRUX.format(label))
        with gzip.open(path, "rt") as f:
            count = 0
            for row in csv.DictReader(f):
                host = row["origin"].partition("://")[2].partition(":")[0]
                rank = int(row["rank"])
                if not 1 <= rank <= 1_000_000 or not host:
                    raise ValueError(f"Bad CrUX origin or tier in {label}")
                count += 1
                weight = 1_000_000 / rank
                while "." in host:
                    if host in domains:
                        signal = stats[host]
                        if label == month:
                            signal[0] += weight
                            signal[1] += 1
                        signal[2] += weight
                    host = host.partition(".")[2]
        if count != 1_000_000:
            raise ValueError(f"Incomplete CrUX panel for {label}")
    return stats


def design(features):
    # Input contract: rank, subnets, current weight, origins, three-month weight sum.
    # Keep the link count for support checks and for the single-month control.
    x = np.asarray(features, dtype=float)
    if x.ndim != 2 or x.shape[1] != 5 or not np.all(np.isfinite(x) & (x > 0)):
        raise ValueError("Expected five complete, positive public features")
    if np.any(x[:, 4] < x[:, 2]):
        raise ValueError("Three-month totals cannot exclude the latest month")
    return np.log1p(np.column_stack([x[:, 0], x[:, 2], x[:, 3], x[:, 4] / 3]))


def fit_pair(x, y):
    return (
        HuberRegressor(max_iter=600).fit(x, y),
        ExtraTreesRegressor(
            n_estimators=100, min_samples_leaf=4, criterion="absolute_error", random_state=42
        ).fit(x, y),
    )


def estimate(pair, x):
    return (pair[0].predict(x) + pair[1].predict(x)) / 2


def cross_fit(x, y, seed=42):
    predictions = np.empty_like(y, dtype=float)
    for train, test in KFold(5, shuffle=True, random_state=seed).split(x):
        predictions[test] = estimate(fit_pair(x[train], y[train]), x[test])
    return predictions


def quantile(errors):
    return float(np.quantile(errors, 0.9, method="higher"))


def paired_interval(old, new):
    # Paired by root. CV training sets overlap, so this is descriptive only.
    draws = np.random.default_rng(42).integers(len(old), size=(5_000, len(old)))
    ratio = np.exp(np.median(new[draws], axis=1) - np.median(old[draws], axis=1))
    return np.round(np.quantile(ratio, [0.025, 0.975]), 4).tolist()


def scores(errors):
    return {
        "median": round(float(np.exp(np.median(errors))), 3),
        "p90": round(float(np.exp(np.quantile(errors, 0.90))), 3),
        "within2": round(float(np.mean(errors <= math.log(2))), 4),
    }


def evaluate(features, y, roots):
    x = design(features)
    control = np.log1p(np.asarray(features)[:, :3])
    limits = np.empty(len(x))
    for train, test in KFold(5, shuffle=True, random_state=42).split(x):
        # No test root, parent or subdomain appears in its own calibration set.
        limits[test] = quantile(np.abs(cross_fit(x[train], y[train]) - y[train]))
    repeats = []
    for seed in SEEDS:
        previous = np.empty(len(x))
        for train, test in KFold(5, shuffle=True, random_state=seed).split(x):
            reg = HuberRegressor(max_iter=600).fit(control[train], y[train])
            previous[test] = reg.predict(control[test])
        proposed = cross_fit(x, y, seed)
        old = np.abs(previous - y)
        new = np.abs(proposed - y)
        repeats.append({"seed": seed, "previous": scores(old), "ensemble": scores(new)})
        if seed == 42:
            report = {
                **scores(new),
                "radius": quantile(new),
                "coverage": round(float(np.mean(new <= limits)), 4),
                "wins": int((new < old).sum()),
                "ratio95": paired_interval(old, new),
            }
            holdouts = {
                root: [round(math.exp(t)), round(math.exp(a)), round(math.exp(b)), round(q, 6)]
                for root, t, a, b, q in zip(roots, y, previous, proposed, limits, strict=True)
            }
    return report, {"splits": repeats, "rows": holdouts}
