"""URL-only PV scenarios and independent checks of regional popularity signals."""

from hashlib import sha256

import numpy as np
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits

from .io import write_json
from .pv_ensemble import paired_interval
from .reach import SEED, WEIGHTS, Cross, K, Sample, cohorts, features, score
from .recovery import samples
from .regional_sources import COUNTERS, DIGEST, INDEX, REGIONAL
from .signal_sources import PUBLIC, ROOT, STUDIES, load

# Indices refer to the fixed regional snapshot. Never pool PV labels across providers.
COLUMNS = {"fr": [2, 6, 7, 8], "us": [2, 6, 7, 8], "regional": [1, 2, 3, 5]}


def vector(key, row, regional):
    if key == "regional":
        # No global Chrome requirement. Only ranking and graph covariates in the base.
        base = np.log([row[0] or 2_000_000, *row[1:4]])
    else:
        base = features(row)
    values = list(regional)
    values[8] = 1e6 / (values[8] or 2e6)
    return np.r_[base, np.log1p([values[i] for i in COLUMNS[key]])]


def weights(key):
    base = np.ones(4) if key == "regional" else WEIGHTS
    return np.r_[base, np.ones(len(COLUMNS[key]))]


def evaluate(x, y, w, seed=SEED, anchor=None):
    """Generate paired outer-fold predictions, with CV+ calibrated inside each fold."""
    out = np.full((len(y), 5), np.nan)
    split = KFold(5, shuffle=True, random_state=seed).split(x)
    for fold, (tr, te) in enumerate(split, 1):
        model = Cross(x[tr], y[tr], seed + fold, w, anchor)
        pred, lo, hi = model.predict(x[te])
        near = model.full.predict(x[te])[2] <= model.full.density
        out[te] = np.column_stack((pred, lo, hi, near, np.full(len(te), fold)))
    return out


def summary(y, old, new):
    pred, lo, hi, near, _ = new.T
    before, after = abs(old - y), abs(pred - y)
    return dict(
        count=len(y),
        baseline=score(before),
        current=score(after),
        coverage=round(float(np.mean((lo <= y) & (y <= hi))), 5),
        near=int(near.sum()),
        wins=int(np.sum(after < before)),
        target=dict(
            baseline=int(np.sum(before < np.log(1.8))),
            hits=int(np.sum(after < np.log(1.8))),
            worst=round(float(np.exp(after.max())), 4),
        ),
        ratio95=paired_interval(before, after),
    )


def records(names, y, old, new):
    return [
        dict(
            domain=name,
            actual=round(np.exp(a)),
            baseline=float(np.exp(b)),
            estimate=float(np.exp(p)),
            low=float(np.exp(low)),
            high=float(np.exp(u)),
            near=bool(near),
            fold=int(f),
        )
        for name, a, b, (p, low, u, near, f) in zip(names, y, old, new, strict=True)
    ]


def counters():
    """Independent 5-day counter task. Sector is used for reporting only."""
    signals = load(COUNTERS)
    rows = [r for r in load(STUDIES / "counter-days.json")["rows"] if all(r["days"])]
    names = [r["host"] for r in rows]
    if len({".".join(h.split(".")[-2:]) for h in names}) != len(names):
        raise ValueError("Shared parent in counter folds")
    x = np.log1p([signals[h] for h in names])
    y = np.log([sum(day[1] for day in r["days"]) for r in rows])
    old = evaluate(x[:, :3], y, np.ones(3))[:, 0]
    new = evaluate(x, y, np.ones(9))
    group = np.array([r["sector"] for r in rows])
    checks = {}
    for key, mask in {
        "cz": np.ones(len(rows), bool),
        "commerce": np.isin(group, ["eshopy", "komercni"]),
        "education": group == "skolstvi",
        "other": ~np.isin(group, ["eshopy", "komercni", "skolstvi"]),
    }.items():
        checks[key] = summary(y[mask], old[mask], new[mask])
    return checks, records(names, y, old, new)


def run():
    index = load(INDEX)["rows"]
    data = load(REGIONAL)
    if data["month"] != "2026-11" or data["markets"] != list(DIGEST):
        raise ValueError("Wrong regional vintage")
    markets = data["rows"]
    sets = cohorts(index)
    sets["regional"] = [Sample(h, "fr", pv, url) for h, (pv, url) in samples(index)["fr"].items()]
    previous = load(STUDIES / "reach-results.json")["report"]
    models, checks, trials, stability = {}, {}, {}, {}

    def raw(key, h):
        return vector(key, index[h], markets.get(h, [0] * 11))

    trained = {}
    for key, sites in sets.items():
        names = [s.domain for s in sites]
        if len({".".join(h.split(".")[-2:]) for h in names}) != len(sites):
            raise ValueError("Duplicate observation")
        x = np.array([raw(key, h) for h in names])
        y = np.log([s.pv for s in sites])
        w = weights(key)
        anchor = None if key == "regional" else len(WEIGHTS)
        new = evaluate(x, y, w, anchor=anchor)
        if key == "regional":
            old = evaluate(x[:, :4], y, np.ones(4))[:, 0]
            absent = np.array([not index[h][9] for h in names])
            checks["absent"] = summary(y[absent], old[absent], new[absent])
        else:
            frozen = {r["domain"]: r for r in previous[key]["records"]}
            if any(
                frozen[s.domain]["actual"] != s.pv or frozen[s.domain]["fold"] != f
                for s, f in zip(sites, new[:, 4], strict=True)
            ):
                raise ValueError("Unmatched baseline")
            old = np.log([frozen[h]["methods"]["cv"] for h in names])
            if key == "fr":
                pro = np.array([s.group == "pro" for s in sites])
                model = Cross(x[~pro], y[~pro], SEED, w, anchor)
                pred = model.predict(x[pro])
                trial = np.column_stack(
                    (
                        *pred,
                        model.full.predict(x[pro])[2] <= model.full.density,
                        np.zeros(pro.sum()),
                    )
                )
                pro_baseline = {r["domain"]: r for r in previous["professional"]["records"]}
                before = np.log([pro_baseline[h]["methods"]["cv"] for h in np.array(names)[pro]])
                checks["professional"] = summary(y[pro], before, trial)
                trials["professional"] = records(
                    np.array(names)[pro].tolist(), y[pro], before, trial
                )
        checks[key] = summary(y, old, new)
        trials[key] = records(names, y, old, new)
        stability[key] = {}
        for seed in (7, 17, 2024, 2026):
            n = len(w) - len(COLUMNS[key])
            control = evaluate(x[:, :n], y, w[:n], seed)[:, 0]
            candidate = evaluate(x, y, w, seed, anchor)
            stability[key][str(seed)] = summary(y, control, candidate)
        fitted = Cross(x, y, SEED, w, anchor)
        trained[key] = fitted
        models[key] = dict(**fitted.export(sites), weights=w.tolist(), columns=COLUMNS[key])
    # Transfer stress test across providers. No target-country observations in fitting.
    for target, source in (("fr", "us"), ("us", "fr")):
        sites = sets[target]
        names = [s.domain for s in sites]
        y = np.log([s.pv for s in sites])
        x = np.array([raw(source, h) for h in names])
        model = trained[source]
        past = {r["domain"]: r for r in previous[target]["records"]}
        old = np.log([past[h]["methods"]["transfer"] for h in names])
        trial = np.column_stack(
            (*model.predict(x), model.full.predict(x)[2] <= model.full.density, np.zeros(len(y)))
        )
        key = "transfer_" + target
        checks[key] = summary(y, old, trial)
        trials[key] = records(names, y, old, trial)
    counter_checks, trials["cz"] = counters()
    checks.update(counter_checks)
    parity = {}
    for h in (
        "36kr.com",
        "jd.com",
        "douban.com",
        "v2ex.com",
        "seu.edu.cn",
        "pku.edu.cn",
        "suda.edu.cn",
        "ahjzu.edu.cn",
    ):
        parity[h] = {}
        for key, sites in sets.items():
            if bool(index[h][9]) == (key == "regional"):
                continue
            model = trained[key]
            target = raw(key, h)[None, :]
            _, order, distance = model.full.predict(target)
            parity[h][key] = dict(
                values=np.exp(model.predict(target)).ravel().tolist(),
                near=bool(distance[0] <= model.full.density),
                peers=[sites[i].domain for i in order[0, :3]],
            )
    meta = dict(
        k=K,
        models=models,
        known=sorted({s.domain for sites in sets.values() for s in sites}),
        digest=sha256(REGIONAL.read_bytes()).hexdigest(),
    )
    write_json(PUBLIC / "regional-model.json", meta)
    write_json(PUBLIC / "regional-summary.json", checks)
    write_json(
        STUDIES / "regional-results.json",
        dict(checks=checks, stability=stability, trials=trials, parity=parity),
    )
    write_json(ROOT / "live/test/fixtures/regional.json", parity)
    for key, s in checks.items():
        print(key, s)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run()
