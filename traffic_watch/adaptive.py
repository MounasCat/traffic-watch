"""Chronological, language-held-out multi-horizon forecasting and browser export."""

from datetime import date, timedelta
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from threadpoolctl import threadpool_limits

from . import wiki_forecast as legacy
from .io import write_json
from .wiki_forecast import language_holdout, load_panel
from .wiki_panel import START

WINDOWS = {1: 28, 7: 8, 30: 4}
CUTS = [0.24, 0.6]
EXPERTS = ["previous", "weekday", "recent", "median", "damped"]
STRENGTH = 8
DEPLOYED = ("auto", "stack", "bayes")
PERIODS = [
    ("fit", "2024-01-01", "2025-01-01"),
    ("select", "2025-01-01", "2025-07-01"),
    ("calibrate", "2025-07-01", "2026-01-01"),
    ("test", "2026-01-01", "2027-01-01"),
]


def features(history, h):
    """Return log forecasts and volatility without using any target values."""
    recent = history[:, -28:]
    weekday = np.median(recent.reshape(-1, 4, 7), axis=1)
    typical = weekday[:, np.arange(h) % 7].sum(axis=1)
    level = recent[:, -7:].mean(axis=1) * h
    raw = np.column_stack(
        [
            history[:, -h:].sum(axis=1),
            typical,
            level,
            np.median(recent, axis=1) * h,
            typical
            * np.clip(
                (1 + recent[:, -3:].mean(axis=1)) / (1 + weekday[:, -3:].mean(axis=1)), 0.5, 2
            )
            ** 0.5,
        ]
    )
    return np.log1p(raw), np.searchsorted(CUTS, np.log1p(recent).std(axis=1), side="right")


def victories(logs, truth):
    errors = np.abs(logs - truth[..., None])
    wins = errors <= errors.min(axis=-1, keepdims=True) + 1e-10
    return wins / np.maximum(1, wins.sum(axis=-1, keepdims=True))


def examples(values, h):
    # Advance exactly one target span. The previous target ends before this origin.
    w = WINDOWS[h]
    back = max(28, h)
    origins = np.arange(values.shape[1] - h, back - 1, -h)[::-1]
    logs, groups = zip(*(features(values[:, t - back : t], h) for t in origins), strict=True)
    logs = np.stack(logs)
    totals = np.stack([values[:, t : t + h].sum(axis=1) for t in origins])
    truth = np.log1p(totals)
    wins = victories(logs, truth)
    sums = np.cumsum(wins, axis=0)
    counts = sums[w - 1 : -1] - np.concatenate([np.zeros_like(sums[:1]), sums[: -w - 1]])
    valid = np.stack(
        [np.isfinite(values[:, t - back - w * h : t + h]).all(axis=1) for t in origins[w:]]
    )
    return dict(
        t=np.broadcast_to(origins[w:, None], valid.shape)[valid],
        host=np.broadcast_to(np.arange(values.shape[0]), valid.shape)[valid],
        group=np.stack(groups)[w:][valid],
        votes=counts[valid],
        logs=logs[w:][valid],
        total=totals[w:][valid],
    )


def stack(x, y):
    """Nonnegative weights summing to one, minimizing smoothed absolute log loss."""
    residuals = x - y[:, None]

    def loss(w):
        r = residuals @ w
        distance = np.hypot(r, 0.01)
        return distance.mean(), (r / distance) @ residuals / len(y)

    result = minimize(
        loss,
        np.full(x.shape[1], 1 / x.shape[1]),
        jac=True,
        method="SLSQP",
        bounds=[(0, 1)] * x.shape[1],
        constraints={"type": "eq", "fun": lambda w: w.sum() - 1},
        tol=1e-10,
    )
    if not result.success:
        raise ValueError(result.message)
    return result.x


def combine(logs, votes, config):
    posterior = (votes + STRENGTH * np.array(config["prior"])) / (
        votes.sum(axis=1, keepdims=True) + STRENGTH
    )
    return {
        **dict(zip(EXPERTS, logs.T, strict=True)),
        "bayes": (logs * posterior).sum(axis=1),
        "stack": logs @ config["weights"],
    }


def fit_group(batch, masks):
    x = batch["logs"]
    y = np.log1p(batch["total"])
    train = masks["fit"]
    config = dict(
        prior=victories(x[train], y[train]).mean(axis=0).round(10).tolist(),
        weights=stack(x[train], y[train]).round(10).tolist(),
    )
    models = combine(x, batch["votes"], config)
    selection = masks["select"]
    scores = {k: float(np.abs(p[selection] - y[selection]).mean()) for k, p in models.items()}
    choice = min(scores, key=scores.get)
    models["auto"] = models[choice]
    config["choice"] = choice
    config["radii"] = {}
    for key in DEPLOYED:
        errors = np.abs(models[key] - y)[masks["calibrate"]]
        index = min(len(errors), int(np.ceil((len(errors) + 1) * 0.9))) - 1
        config["radii"][key] = float(np.partition(errors, index)[index])
    return config, scores, models


def paired_change(y, baseline, candidate, languages):
    # Resample complete language clusters, preserving all dates and projects.
    _, index = np.unique(languages, return_inverse=True)
    log_y = np.log1p(y)
    delta = np.abs(candidate - log_y) - np.abs(baseline - log_y)
    sums = np.bincount(index, weights=delta)
    counts = np.bincount(index)
    draw = np.random.default_rng(42).integers(len(sums), size=(2000, len(sums)))
    changes = sums[draw].sum(axis=1) / counts[draw].sum(axis=1)
    return dict(delta=float(delta.mean()), bounds=np.quantile(changes, [0.025, 0.975]).tolist())


def metrics(y, p):
    e = np.abs(np.log1p(y) - p)
    return dict(
        median=float(np.expm1(np.median(e))),
        p90=float(np.expm1(np.quantile(e, 0.9))),
        loss=float(e.mean()),
        wape=float(np.abs(np.expm1(p) - y).sum() / y.sum()) if y.sum() else None,
    )


def compare_monthly(values, hosts, data, test, candidate):
    """Match host AND cutoff before comparing with the longer-history model."""
    held = np.array([language_holdout(s) for s in hosts])
    train, _, origins = legacy.split_windows(values.shape[1])
    _, x, _, _, y = legacy.examples(values, train, ~held)
    model = legacy.model_fit(x, y)
    predictions = {}
    for t in origins:
        rows, x, prior, _, _ = legacy.window(values, t)
        logs = legacy.adaptive_log(model, x, prior)
        for j, p in zip(rows, logs, strict=True):
            predictions[t, j] = np.log1p(np.rint(np.expm1(p)))
    indices = np.array(
        [i for i in np.flatnonzero(test) if (data["t"][i], data["host"][i]) in predictions]
    )
    old = np.array([predictions[data["t"][i], data["host"][i]] for i in indices])
    truth = data["total"][indices]
    new = candidate[indices]
    languages = np.array([s.split(".")[0] for s in hosts])[data["host"][indices]]
    return dict(
        rows=len(indices),
        legacy=metrics(truth, old),
        stack=metrics(truth, new),
        change=paired_change(truth, old, new, languages),
    )


def study(values, hosts, h):
    data = examples(values, h)
    held = np.array([language_holdout(s) for s in hosts])[data["host"]]

    def day(s):
        return (date.fromisoformat(s) - START).days

    masks = {
        k: (data["t"] >= day(a)) & (data["t"] + h <= day(b)) & (held if k == "test" else ~held)
        for k, a, b in PERIODS
    }
    test = masks["test"]
    groups = []
    predictions = {k: np.zeros(len(held)) for k in [*EXPERTS, "bayes", "stack", "auto"]}
    radius = {k: np.zeros(len(held)) for k in DEPLOYED}
    details = []
    for g in range(len(CUTS) + 1):
        subset = data["group"] == g
        split = {k: v[subset] for k, v in masks.items()}
        cfg, scores, models = fit_group({k: v[subset] for k, v in data.items()}, split)
        groups.append(cfg)
        details.append(
            dict(rows={k: int(v.sum()) for k, v in split.items()}, validationLoss=scores)
        )
        for key, p in models.items():
            predictions[key][subset] = p
        for key in DEPLOYED:
            radius[key][subset] = cfg["radii"][key]

    def stamp(t):
        return str(START + timedelta(days=int(t)))

    def summary(mask, keys):
        y = data["total"][mask]
        coverage = {
            k: float((np.abs(np.log1p(y) - predictions[k][mask]) <= radius[k][mask] + 1e-10).mean())
            for k in DEPLOYED
        }
        return dict(
            rows=len(y),
            coverage=coverage,
            methods={k: metrics(y, predictions[k][mask]) for k in keys},
        )

    times = np.unique(data["t"][test])
    series = []
    for t in times:
        series.append(
            dict(
                start=stamp(t),
                end=stamp(t + h - 1),
                **summary(test & (data["t"] == t), ["previous", *DEPLOYED]),
            )
        )
    sites = [hosts[j] for j in np.unique(data["host"][test])]
    totals = summary(test, predictions)
    languages = np.array([s.split(".")[0] for s in hosts])[data["host"][test]]
    for key in DEPLOYED:
        totals["methods"][key]["change"] = paired_change(
            data["total"][test], predictions["previous"][test], predictions[key][test], languages
        )
    for g, d in enumerate(details):
        d["result"] = summary(test & (data["group"] == g), predictions)
    out = dict(
        history=max(28, h) + h * WINDOWS[h],
        groups=groups,
        windows=len(times),
        sites=len(sites),
        languages=len({s.split(".")[0] for s in sites}),
        start=series[0]["start"],
        end=series[-1]["end"],
        **totals,
    )
    demo = []
    for name in ("zh.wikipedia.org", "en.wikipedia.org", "de.wiktionary.org"):
        j = hosts.index(name)
        t = times[-1]
        example = (data["t"] == t) & (data["host"] == j)
        demo.append(
            dict(
                host=name,
                history=values[j, t - out["history"] : t].astype(int).tolist(),
                actual=int(data["total"][example].item()),
                predictions={k: float(np.expm1(predictions[k][example].item())) for k in DEPLOYED},
            )
        )
    audit = dict(groups=details, series=series)
    if h == legacy.DAYS:
        audit["matched"] = compare_monthly(values, hosts, data, test, predictions["stack"])
    return out, audit, demo


def run():
    meta, hosts, values = load_panel(Path("data/wiki"))
    model = dict(
        panelSHA256=meta["panelSHA256"], cuts=CUTS, strength=STRENGTH, experts=EXPERTS, horizons={}
    )
    audit = dict(periods=PERIODS, results={})
    for h in WINDOWS:
        result, details, demo = study(values, hosts, h)
        audit["results"][h] = details
        model["horizons"][h] = dict(**result, examples=demo)
        print(
            h,
            result["sites"],
            result["languages"],
            result["rows"],
            result["coverage"],
            [r["choice"] for r in result["groups"]],
            result["methods"]["stack"],
        )
    write_json(Path("live/src/data/horizons.json"), model)
    write_json(Path("data/studies/horizons.json"), dict(model=model, **audit))


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run()
