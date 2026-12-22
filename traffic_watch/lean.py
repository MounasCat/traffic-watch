"""Fit compact calendar-month regressions and replay the browser's fallback chain."""

from hashlib import sha256

import numpy as np
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits

from . import monthly
from .io import write_json
from .reach import SEED, Cross, K, cohorts, linear, regression
from .regional_sources import DIGEST, INDEX, REGIONAL
from .signal_sources import PUBLIC, ROOT, load

# Raw monthly.features columns, in the same order as live/src/reach.js.
CORE = [0, 4, 6, 8, 10, 11, 12, 13, 14, 17]


def design(x):
    """Use log contrasts to separate home, subdomain and regional concentration."""
    heat, origins, home, global_home, local_n, local_heat, strong, peak = x[
        :, [4, 5, 10, 11, 14, 15, 16, 17]
    ].T
    gaps = np.column_stack(
        (
            local_heat - home,
            peak - home,
            peak - global_home,
            local_n - local_heat,
            global_home - heat,
            peak - local_heat,
            origins - local_n,
            local_n - strong,
            (local_n - strong) * peak,
            (peak - local_heat) * peak,
            (global_home - heat) * heat,
            (home - local_heat) * local_heat,
        )
    )
    return np.column_stack((x[:, CORE], gaps.clip(-3, 3)))


def coefficients(a, y):
    """Standardize only the main effects. Fold the transform into the exported slopes."""
    n = len(CORE)
    center = a[:, :n].mean(axis=0)
    scale = a[:, :n].std(axis=0).clip(0.25)
    b = regression(np.column_stack(((a[:, :n] - center) / scale, a[:, n:])), y)
    b[1 : 1 + n] /= scale
    b[0] -= b[1 : 1 + n] @ center
    return b


class Compact:
    """One point prediction. Five paired residual sets for CV+ limits only."""

    def __init__(self, x, y, seed):
        a = design(x)
        self.coef = coefficients(a, y)
        self.folds = []
        for train, test in KFold(5, shuffle=True, random_state=seed).split(a):
            b = coefficients(a[train], y[train])
            residuals = abs(linear(a[test], b) - y[test])
            self.folds.append((b, residuals))

    def predict(self, x):
        a = design(x)
        p = linear(a, self.coef)
        low, high = [], []
        for b, errors in self.folds:
            q = linear(a, b)[:, None]
            low.append(q - errors)
            high.append(q + errors)
        lo, hi = np.hstack(low), np.hstack(high)
        i = int(0.1 * (lo.shape[1] + 1)) - 1
        return np.column_stack(
            (
                p,
                np.minimum(p, np.sort(lo, axis=1)[:, i]),
                np.maximum(p, np.sort(hi, axis=1)[:, -1 - i]),
            )
        )

    def export(self, model, sites):
        # The browser still uses the original 18-dimensional geometry, never PV,
        # for the support check and selection of illustrative peers.
        matrix, limit = monthly.leverage(model)
        return dict(
            names=[s.domain for s in sites],
            pv=[s.pv for s in sites],
            sources=[s.source for s in sites],
            center=model.full.mean.tolist(),
            scale=model.full.std.tolist(),
            density=model.full.density,
            precision=matrix.tolist(),
            limit=limit,
            k=K,
            weights=monthly.W.tolist(),
            columns=[2, 6, 7, 8, *monthly.EXTRA],
            core=CORE,
            coef=self.coef.tolist(),
            folds=[dict(coef=b.tolist(), errors=e.tolist()) for b, e in self.folds],
        )


def evaluate(x, y, query, seed, fold):
    """Score every row, including refusals. Track both the audit and UI estimates."""
    model, prior = monthly.fit(x, y, seed)
    old = monthly.apply(model, prior, query, fold)
    # Atypical combinations must still pass the 14-variable fallback's distance gate.
    supported = old[:, 3].astype(bool)
    near = model.full.predict(query)[2] <= model.full.density
    chosen = near & supported
    result = np.where(chosen[:, None], Compact(x, y, seed).predict(query), old[:, :3])
    # Only the browser path can fall back one step further to the global model.
    global_model = Cross(x[:, :10], y, seed)
    fallback = ~supported & (
        global_model.full.predict(query[:, :10])[2] <= global_model.full.density
    )
    visible = np.where(
        fallback[:, None], np.column_stack(global_model.predict(query[:, :10])), result
    )
    return np.column_stack(
        (
            result,
            supported,
            old[:, 4],
            old[:, 0],
            chosen,
            fallback,
            visible,
            chosen & ~old[:, 6].astype(bool),
        )
    )


def compare(x, y, seed=SEED):
    out = np.empty((len(y), 12))
    for fold, (train, test) in enumerate(KFold(5, shuffle=True, random_state=seed).split(x), 1):
        out[test] = evaluate(x[train], y[train], x[test], seed + fold, fold)
    return out


def snapshot():
    index = load(INDEX)["rows"]
    data = load(REGIONAL)
    if data["month"] != "2026-11" or data["markets"] != list(DIGEST):
        raise ValueError("Wrong regional snapshot")

    def raw(domain):
        return monthly.features(index[domain], data["rows"].get(domain, [0] * 11))

    return cohorts(index), raw


def export_model():
    sets, raw = snapshot()
    sites = sets["fr"]
    x = np.stack([raw(s.domain) for s in sites])
    y = np.log([s.pv for s in sites])
    model, _ = monthly.fit(x, y, SEED)
    packed = Compact(x, y, SEED).export(model, sites)
    packed["digest"] = sha256(REGIONAL.read_bytes()).hexdigest()
    write_json(PUBLIC / "lean-model.json", packed)
    parity = {}
    domains = (
        "v2ex.com",
        "36kr.com",
        "douban.com",
        "pku.edu.cn",
        "seu.edu.cn",
        "jd.com",
        "acfun.cn",
        "4399.cn",
        "blcu.edu.cn",
    )
    q = np.stack([raw(domain) for domain in domains])
    trial = evaluate(x, y, q, SEED, 0)
    orders = model.full.predict(q)[1]
    for domain, result, order in zip(domains, trial, orders, strict=True):
        parity[domain] = dict(
            updated=bool(result[6]),
            atypical=bool(result[11]),
            values=np.exp(result[:3]).tolist(),
            peers=[sites[i].domain for i in order[:3]],
        )
    write_json(ROOT / "live/test/fixtures/lean.json", parity)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        export_model()
