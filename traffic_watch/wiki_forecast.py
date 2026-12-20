"""Rolling 30-day forecasts from the verified daily Wikimedia panel."""

import argparse
import gzip
import json
from datetime import timedelta
from hashlib import sha256
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from .io import write_json
from .wiki_panel import END, START

DAYS = 30
TEST_WINDOWS = 11
CAL_WINDOWS = 3
LARGE_SITE = 1_000_000
VOLUME_BINS = [10_000, 100_000, LARGE_SITE]


def language_holdout(host):
    # Reserve all projects in a language together, without using outcomes.
    language = host.split(".")[0].encode()
    return int(sha256(language).hexdigest(), 16) % 5 == 0


def history_features(history):
    """All slices are relative to the first forecast day, which is excluded."""
    last = history[:, -90:]
    annual = history[:, -394:-334]  # two adjacent 30-day windows, offset by 52 weeks
    if history.shape[1] < 394 or not np.isfinite(last).all() or not np.isfinite(annual).all():
        raise ValueError("Incomplete recent or seasonal history")
    prior = last[:, -30:].sum(axis=1)
    days = last[:, -56:].reshape(-1, 8, 7)
    weekday = np.median(days, axis=1)
    typical = weekday[:, np.arange(DAYS) % 7].sum(axis=1)
    reference = np.log1p(typical)
    yearly = np.log1p(annual[:, 30:].sum(axis=1)) - np.log1p(annual[:, :30].sum(axis=1))
    trend = [
        np.log1p(DAYS * last[:, -span:].mean(axis=1)) - reference for span in (7, 14, 30, 60, 90)
    ]
    logs = np.log1p(last)
    x = np.column_stack(
        [
            reference,
            *trend,
            yearly,
            logs.std(axis=1),
            np.std(np.log1p(weekday), axis=1),
            np.log1p(last[:, -30:].max(axis=1)) - np.log1p(prior / DAYS),
            np.log1p(np.median(last, axis=1) * DAYS) - reference,
        ]
    )
    return x, prior, typical


def window(values, start):
    if start < 394 or start + DAYS > values.shape[1]:
        raise ValueError("Expected complete temporal boundaries")
    valid = np.isfinite(values[:, start - 90 : start + DAYS]).all(axis=1)
    valid &= np.isfinite(values[:, start - 394 : start - 334]).all(axis=1)
    rows = np.flatnonzero(valid)
    x, prior, typical = history_features(values[rows, :start])
    actual = values[rows, start : start + DAYS].sum(axis=1)
    return rows, x, prior, typical, actual


def split_windows(length):
    starts = np.arange(length - DAYS, 393, -DAYS)[::-1]
    if len(starts) <= TEST_WINDOWS + CAL_WINDOWS:
        raise ValueError("Panel too short")
    return np.split(starts, [-TEST_WINDOWS - CAL_WINDOWS, -TEST_WINDOWS])


def examples(values, starts, allowed):
    groups = [window(values, start) for start in starts]
    rows, x, prior, typical, actual = [np.concatenate(v) for v in zip(*groups, strict=True)]
    keep = allowed[rows]
    return rows[keep], x[keep], prior[keep], typical[keep], actual[keep]


def model_fit(x, y):
    # Correct the robust weekday baseline in log space, sharing examples
    # across sites without host identifiers or contemporaneous traffic.
    return HistGradientBoostingRegressor(
        loss="absolute_error",
        max_leaf_nodes=9,
        min_samples_leaf=45,
        max_iter=90,
        learning_rate=0.06,
        early_stopping=False,
        random_state=42,
    ).fit(x, np.log1p(y) - x[:, 0])


def radii(errors, prior):
    def quantile(v):
        k = min(len(v), int(np.ceil(0.90 * (len(v) + 1))))
        return float(np.partition(v, k - 1)[k - 1])

    levels = np.digitize(prior, VOLUME_BINS)
    return np.array(
        [
            quantile(errors[levels == level]) if np.sum(levels == level) >= 50 else quantile(errors)
            for level in range(4)
        ]
    )


def adaptive_log(model, x, prior):
    # Preceding traffic only. Keep the low-variance baseline for smaller sites.
    learned = np.maximum(0, model.predict(x) + x[:, 0])
    return np.where(prior >= LARGE_SITE, learned, np.log1p(prior))


def forecast(model, x, prior, cal):
    log = adaptive_log(model, x, prior)
    radius = cal[np.digitize(prior, VOLUME_BINS)]
    return (
        np.rint(np.expm1(log)),
        np.maximum(0, np.floor(np.expm1(log - radius))),
        np.ceil(np.expm1(log + radius)),
    )


def score(rows, truth, predictions, lower, upper, selected):
    actual = truth[selected]
    result = {
        "windows": int(selected.sum()),
        "projects": len(np.unique(rows[selected])),
        "coverage": round(
            float(np.mean((actual >= lower[selected]) & (actual <= upper[selected]))), 5
        ),
        "methods": {},
    }
    for name, prediction in predictions.items():
        diff = np.abs(actual - prediction[selected])
        result["methods"][name] = {
            "wape": round(float(diff.sum() / actual.sum()), 6),
            "mdape": round(float(np.median(diff[actual > 0] / actual[actual > 0])), 6),
        }
    return result


def load_panel(directory):
    meta = json.loads((directory / "sources.json").read_text())
    with gzip.open(directory / "daily.json.gz") as stream:
        payload = stream.read()
    if sha256(payload).hexdigest() != meta["panelSHA256"]:
        raise ValueError("Daily panel checksum mismatch")
    data = json.loads(payload)
    rows = data["rows"]
    values = np.array(list(rows.values()), dtype=float)
    if (
        data["start"] != str(START)
        or data["end"] != str(END)
        or values.shape != (meta["series"], (END - START).days + 1)
        or np.isfinite(values).sum() != meta["days"]
        or np.any(values < 0)
        or set(rows) != set(meta["responseSHA256"])
    ):
        raise ValueError("Inconsistent Wikimedia panel")
    return meta, list(rows), values


def run(directory, output):
    meta, hosts, values = load_panel(directory)
    holdout = np.array([language_holdout(host) for host in hosts])
    train, calibrate, test = split_windows(values.shape[1])
    _, x, _, _, y = examples(values, train, ~holdout)
    model = model_fit(x, y)
    _, cx, prior, _, cy = examples(values, calibrate, ~holdout)
    cal = radii(np.abs(np.log1p(cy) - adaptive_log(model, cx, prior)), prior)
    rows, tx, previous, weekly, actual = examples(values, test, np.ones(len(hosts), dtype=bool))
    predicted, lower, upper = forecast(model, tx, previous, cal)
    predictions = {
        "last": previous,
        "weekly": weekly,
        "boost": np.rint(np.expm1(np.maximum(0, model.predict(tx) + tx[:, 0]))),
        "adaptive": predicted,
    }
    stats = {
        "start": str(START),
        "end": str(END),
        "series": len(hosts),
        "days": meta["days"],
        "families": len(meta["families"]),
        "panelSHA256": meta["panelSHA256"],
        "train": len(y),
        "threshold": LARGE_SITE,
        "calibrate": len(cy),
        "testWindows": len(test),
        "periods": [
            [
                str(START + timedelta(days=int(part[0]))),
                str(START + timedelta(days=int(part[-1] + DAYS - 1))),
            ]
            for part in (train, calibrate, test)
        ],
        "calibration": cal.tolist(),
        "all": score(rows, actual, predictions, lower, upper, np.ones(len(rows), dtype=bool)),
        "unseen": score(rows, actual, predictions, lower, upper, holdout[rows]),
    }
    # Only ship the final observed window and its honest out-of-time predictions.
    # A short history can still supply measurements, but never a fabricated forecast.
    snapshot = {}
    for i, host in enumerate(hosts):
        daily = values[i, -DAYS:]
        if np.isfinite(daily).all():
            snapshot[host] = {"daily": daily.astype(int).tolist()}
    final, fx, prior, _, _ = window(values, int(test[-1]))
    for i, prev, point, low, high in zip(
        final, prior, *forecast(model, fx, prior, cal), strict=True
    ):
        snapshot[hosts[i]].update(
            estimate=int(point),
            lower=int(low),
            upper=int(high),
            unseen=bool(holdout[i]),
            boosted=bool(prev >= LARGE_SITE),
        )
    stats["latest"] = {"projects": len(snapshot), "predictions": len(final)}
    print(stats)
    write_json(output / "wiki-forecast.json", stats)
    write_json(
        output / "wiki-month.json",
        {
            "start": str(END - timedelta(days=29)),
            "end": str(END),
            "rows": snapshot,
            "panelSHA256": meta["panelSHA256"],
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=2):
        run(args.directory, args.output)
