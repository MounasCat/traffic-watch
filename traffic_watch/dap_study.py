"""Replay the US URL-only model, including withheld and out-of-domain estimates."""

from dataclasses import dataclass
from statistics import mean

import numpy as np
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits

from . import lean, regional
from .dap_calibration import Calibrated
from .io import write_json
from .reach import SEED, WEIGHTS, Cross, Sample
from .regional_sources import INDEX
from .signal_sources import PUBLIC, ROOT, STUDIES, load

SEEDS = (SEED, 7, 17, 2024, 2026)
RESULTS = STUDIES / "dap-calibration.json"
OVERLAY = PUBLIC / RESULTS.name
FIXTURE = ROOT / "live/test/fixtures" / RESULTS.name
N_FEATURES = len(regional.weights("us"))


@dataclass
class Trial:
    # Four matrices of log PV, each with columns [point, low, high].
    baseline: np.ndarray
    current: np.ndarray
    symmetric: np.ndarray
    fallback: np.ndarray
    near: np.ndarray
    use_global: np.ndarray
    fold: np.ndarray


def supported(model, query):
    return model.full.predict(query)[2] <= model.full.density


def evaluate(x, y, splits, seed=SEED):
    """Train only on the supplied domain indexes. Each test index occurs once."""
    matrices = [np.empty((len(x), 3)) for _ in range(4)]
    prior, new, symmetric, fallback = matrices
    near = np.zeros(len(x), dtype=bool)
    global_only = np.zeros_like(near)
    folds = np.zeros(len(x), dtype=int)
    for fold, (train, test) in enumerate(splits, 1):
        if (
            len(np.unique(test)) != len(test)
            or len(np.unique(train)) != len(train)
            or np.intersect1d(train, test).size
            or folds[test].any()
        ):
            raise ValueError("Overlapping evaluation domains")
        model = Calibrated(x[train], y[train], seed + fold)
        query = x[test]
        prior[test] = np.column_stack(model.baseline.predict(query))
        new[test] = model.predict(query)
        symmetric[test] = model.predict(query, symmetric=True)
        near[test] = supported(model.baseline, query)
        # As on the page, the global fallback uses the original ten signals.
        core = x[:, : len(WEIGHTS)]
        global_model = Cross(core[train], y[train], seed + fold)
        fallback[test] = np.column_stack(global_model.predict(core[test]))
        global_only[test] = ~near[test] & supported(global_model, core[test])
        folds[test] = fold
    if not folds.all():
        raise ValueError("Missing evaluation domains")
    return Trial(*matrices, near, global_only, folds)


def diagnostics(y, estimates):
    """Use unrounded log errors for both point and interval scoring."""
    point, low, high = estimates.T
    errors = np.abs(point - y)
    below = np.maximum(low - y, 0)
    above = np.maximum(y - high, 0)
    width = high - low
    # The 90% interval score penalizes missing PV on *either* side, as well
    # as excessive width. Lower is better. It is evaluated in log PV.
    return dict(
        n=len(y),
        hits=int(np.sum(errors < np.log(1.8))),
        median=round(float(np.exp(np.median(errors))), 4),
        p90=round(float(np.exp(np.quantile(errors, 0.9))), 4),
        worst=round(float(np.exp(errors.max())), 4),
        meanLogError=round(float(errors.mean()), 5),
        below=int(np.sum(below > 0)),
        above=int(np.sum(above > 0)),
        covered=int(np.sum((low <= y) & (y <= high))),
        medianRatio=round(float(np.exp(np.median(width))), 3),
        intervalScore=round(float(np.mean(width + 20 * (below + above))), 5),
    )


def page(y, values, trial):
    # Withhold on insufficient support. Round outward before the 100x cutoff.
    estimates = np.where(trial.use_global[:, None], trial.fallback, values)
    supported = trial.near | trial.use_global
    low, high = np.exp(estimates[:, 1:]).T
    visible = supported & (np.ceil(high) <= 100 * np.floor(low))
    return dict(
        near=int(trial.near.sum()),
        fallback=int(trial.use_global.sum()),
        noRange=int((~supported).sum()),
        ranges=diagnostics(y[supported], estimates[supported]) if supported.any() else None,
        visible=int(visible.sum()),
        visibleHits=int(np.sum(visible & (np.abs(y - estimates[:, 0]) < np.log(1.8)))),
    )


def report(y, trial):
    return dict(
        baseline=diagnostics(y, trial.baseline),
        symmetric=diagnostics(y, trial.symmetric),
        current=diagnostics(y, trial.current),
        baselinePage=page(y, trial.baseline, trial),
        currentPage=page(y, trial.current, trial),
    )


def records(samples, trial):
    rows = []
    for i, sample in enumerate(samples):
        use_global = trial.use_global[i]
        rows.append(
            dict(
                domain=sample.domain,
                actual=sample.pv,
                fold=int(trial.fold[i]),
                route="regional" if trial.near[i] else "global" if use_global else "none",
                baseline=np.exp(trial.baseline[i]).tolist(),
                current=np.exp(trial.current[i]).tolist(),
                symmetric=np.exp(trial.symmetric[i, 1:]).tolist(),
                fallback=np.exp(trial.fallback[i]).tolist() if use_global else None,
            )
        )
    return rows


def comparison(y, trial):
    """Match the existing public scorecard. Its point scores include all rows."""
    values = np.column_stack((trial.current, trial.near, trial.fold))
    return regional.summary(y, trial.baseline[:, 0], values)


def unmatched():
    # This is a different sampling frame. The older DAP screen required graph
    # links and at least one participating *host* with Chrome coverage. Keep
    # all excluded roots with complete replacement signals for stress testing.
    index = load(INDEX)["rows"]
    return [
        Sample(name, "us", pv, "https://analytics.usa.gov/")
        for name, (_, _, _, _, pv, matched) in load(PUBLIC / "pv-cohort.json")["rows"].items()
        if not matched and name in index and all(index[name][9:12])
    ]


def transfer(model, global_model, query):
    """Score a whole outside group with no target labels in the fit or calibration."""
    core = query[:, : len(WEIGHTS)]
    near = supported(model.baseline, query)
    return Trial(
        np.column_stack(model.baseline.predict(query)),
        model.predict(query),
        model.predict(query, symmetric=True),
        np.column_stack(global_model.predict(core)),
        near,
        ~near & supported(global_model, core),
        np.zeros(len(query), dtype=int),
    )


def parity(model, raw):
    # Use the same URL cases as the regional study so peer order and fallback
    # can be checked separately from the new point and interval calculations.
    cases = load(STUDIES / "regional-results.json")["parity"]
    return {
        domain: np.exp(model.predict(raw(domain)[None, :N_FEATURES])[0]).tolist()
        for domain, groups in cases.items()
        if "us" in groups
    }


def run():
    sets, raw = lean.snapshot()
    train = sets["us"]
    held = unmatched()
    all_domains = [s.domain for s in train + held + sets["fr"]]
    if len(set(all_domains)) != len(all_domains):
        raise ValueError("Overlapping train and test sources")

    def inputs(samples):
        x = np.stack([raw(s.domain)[:N_FEATURES] for s in samples])
        return x, np.log([s.pv for s in samples])

    x, y = inputs(train)
    results, trials, checks = {}, {}, {}
    for seed in SEEDS:
        splits = KFold(5, shuffle=True, random_state=seed).split(x)
        trial = evaluate(x, y, splits, seed)
        results[str(seed)] = report(y, trial)
        if seed == SEED:
            checks["us"] = comparison(y, trial)
            trials["us"] = records(train, trial)

    # Fixed, signal-defined folds also test a shift in main-site DNS coverage.
    ranked = np.flatnonzero(x[:, lean.Feature.DNS_HOME_RANK] >= np.log(2))
    missing = np.setdiff1d(np.arange(len(x)), ranked)
    dns = evaluate(x, y, [(ranked, missing), (missing, ranked)])
    results["dns"] = report(y, dns)
    trials["dns"] = records(train, dns)
    for label, ids in (("missing", missing), ("ranked", ranked)):
        results[label] = {
            key: diagnostics(y[ids], getattr(dns, key)[ids]) for key in ("baseline", "current")
        }

    model = Calibrated(x, y)
    global_model = Cross(x[:, : len(WEIGHTS)], y, SEED)
    for label, samples in (("transfer_fr", sets["fr"]), ("unmatched", held)):
        query, actual = inputs(samples)
        trial = transfer(model, global_model, query)
        results[label] = report(actual, trial)
        trials[label] = records(samples, trial)
        if label == "transfer_fr":
            checks[label] = comparison(actual, trial)

    # Reverse stress test. The French production model and its label pool stay
    # separate. Retain all targets even if the browser would withhold a point.
    fr = sets["fr"]
    fx = np.stack([raw(s.domain) for s in fr])
    fy = np.log([s.pv for s in fr])
    query = np.stack([raw(s.domain) for s in train])
    french = lean.evaluate(fx, fy, query, SEED, 0)
    results["frToUs"] = diagnostics(y, french[:, lean.AUDIT_VALUES])

    # Give the dashboard the denominators behind the headline point score.
    primary = results[str(SEED)]
    checks["us"].update(
        ranges=primary["currentPage"]["ranges"]["n"],
        visible=primary["currentPage"]["visible"],
        oldRatio=primary["baseline"]["medianRatio"],
        ratio=primary["current"]["medianRatio"],
        unmatched=results["unmatched"]["current"],
        repeatedP90={
            method: round(mean(results[str(seed)][method]["p90"] for seed in SEEDS), 3)
            for method in ("baseline", "current")
        },
    )
    write_json(RESULTS, dict(reports=results, trials=trials, checks=checks))
    write_json(OVERLAY, dict(**model.export(), checks=checks))
    write_json(FIXTURE, parity(model, raw))
    for label, check in checks.items():
        print(label, check)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run()
