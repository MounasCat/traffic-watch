"""Fit compact calendar-month regressions and replay the browser's fallback chain."""

from enum import IntEnum
from hashlib import sha256

import numpy as np
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits

from . import monthly
from .io import write_json
from .reach import SEED, WEIGHTS, Cross, K, cohorts, linear, regression
from .regional import COLUMNS
from .regional_sources import DIGEST, INDEX, REGIONAL
from .signal_sources import PUBLIC, ROOT, load


class Feature(IntEnum):
    """Input positions shared by monthly.features and live/src/reach.js."""

    # Global ranking, link graph and Chrome history from reach.features.
    TRANCO = 0
    HARMONIC = 1
    PAGE_RANK = 2
    HOSTS = 3
    GLOBAL_HEAT = 4
    GLOBAL_ORIGINS = 5
    SIX_MONTH_MEAN = 6
    BEST_TIER = 7
    TREND = 8
    MONTHS_PRESENT = 9
    # Main-site and DNS fields from regional.vector, followed by monthly.EXTRA.
    REGIONAL_HOME = 10
    GLOBAL_HOME = 11
    DNS_HOSTS = 12
    DNS_HOME_RANK = 13
    REGIONAL_ORIGINS = 14
    REGIONAL_HEAT = 15
    STRONG_MARKETS = 16
    PEAK_MARKET_HEAT = 17


# The browser reads this order from the model. The first ten global columns
# used for the fallback are a different selection of the same raw inputs.
CORE = [
    Feature.TRANCO,
    Feature.GLOBAL_HEAT,
    Feature.SIX_MONTH_MEAN,
    Feature.TREND,
    Feature.REGIONAL_HOME,
    Feature.GLOBAL_HOME,
    Feature.DNS_HOSTS,
    Feature.DNS_HOME_RANK,
    Feature.REGIONAL_ORIGINS,
    Feature.PEAK_MARKET_HEAT,
]


class TrialColumn(IntEnum):
    """Column order returned by evaluate and compare. PV values are natural logs."""

    # The first seven fields match monthly.apply. UPDATED flags the newer model.
    ESTIMATE = 0
    LOW = 1
    HIGH = 2
    SUPPORTED = 3
    FOLD = 4
    BASELINE = 5
    UPDATED = 6
    # The page can fall back to global features, or withhold the estimate entirely.
    GLOBAL_FALLBACK = 7
    PAGE_ESTIMATE = 8
    PAGE_LOW = 9
    PAGE_HIGH = 10
    ATYPICAL = 11


# The three log PV columns are always ordered as point, lower and upper.
AUDIT_VALUES = slice(TrialColumn.ESTIMATE, TrialColumn.HIGH + 1)
PAGE_VALUES = slice(TrialColumn.PAGE_ESTIMATE, TrialColumn.PAGE_HIGH + 1)


def design(x):
    """Append twelve bounded log contrasts to the ten main effects per domain."""
    heat, origins = x[:, Feature.GLOBAL_HEAT], x[:, Feature.GLOBAL_ORIGINS]
    home, global_home = x[:, Feature.REGIONAL_HOME], x[:, Feature.GLOBAL_HOME]
    local_n, local_heat = x[:, Feature.REGIONAL_ORIGINS], x[:, Feature.REGIONAL_HEAT]
    strong, peak = x[:, Feature.STRONG_MARKETS], x[:, Feature.PEAK_MARKET_HEAT]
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


def coefficients(a, y, *, ridge=3, delta=0.5):
    """Standardize only the main effects. Fold the transform into the exported slopes."""
    n = len(CORE)
    center = a[:, :n].mean(axis=0)
    scale = a[:, :n].std(axis=0).clip(0.25)
    b = regression(
        np.column_stack(((a[:, :n] - center) / scale, a[:, n:])), y, ridge=ridge, delta=delta
    )
    b[1 : 1 + n] /= scale
    b[0] -= b[1 : 1 + n] @ center
    return b


class Compact:
    """One point prediction. Five paired residual sets for CV+ limits only."""

    # Keep the same CV+ pairing when a study changes the features or loss.
    design = staticmethod(design)
    coefficients = staticmethod(coefficients)

    def __init__(self, x, y, seed):
        a = self.design(x)
        self.coef = self.coefficients(a, y)
        self.folds = []
        for train, test in KFold(5, shuffle=True, random_state=seed).split(a):
            b = self.coefficients(a[train], y[train])
            residuals = abs(linear(a[test], b) - y[test])
            self.folds.append((b, residuals))

    def predict(self, x):
        """Return (estimate, lower, upper) in log PV for each input domain."""
        a = self.design(x)
        p = linear(a, self.coef)
        low, high = [], []
        # Pair each fold's prediction only with its own held-out residuals.
        for coef, errors in self.folds:
            fold_points = linear(a, coef)[:, None]
            low.append(fold_points - errors)
            high.append(fold_points + errors)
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
            columns=[*COLUMNS["fr"], *monthly.EXTRA],
            core=CORE,
            coef=self.coef.tolist(),
            folds=[dict(coef=b.tolist(), errors=e.tolist()) for b, e in self.folds],
        )


def evaluate(x, y, query, seed, fold):
    """Fit on (x, log PV) and return one TrialColumn row per held-out domain.

    Audit scores include every domain. Browser estimates are eligible for display
    only if SUPPORTED or GLOBAL_FALLBACK is set and the interval is narrow enough.
    """
    model, prior = monthly.fit(x, y, seed)
    previous = monthly.apply(model, prior, query, fold)

    # Reuse the previous support check. If the 18-signal combination is unusual,
    # the 14-signal regional model must independently find close enough peers.
    supported = previous[:, TrialColumn.SUPPORTED].astype(bool)
    _, _, distance = model.full.predict(query)
    use_compact = (distance <= model.full.density) & supported
    atypical = use_compact & ~previous[:, TrialColumn.UPDATED].astype(bool)
    audit = np.where(
        use_compact[:, None],
        Compact(x, y, seed).predict(query),
        previous[:, AUDIT_VALUES],
    )

    # Only the browser may retry with the global features when both gates fail.
    global_model = Cross(x[:, : len(WEIGHTS)], y, seed)
    global_query = query[:, : len(WEIGHTS)]
    _, _, global_distance = global_model.full.predict(global_query)
    use_global = ~supported & (global_distance <= global_model.full.density)
    page = np.where(use_global[:, None], np.column_stack(global_model.predict(global_query)), audit)
    return np.column_stack(
        (
            audit,
            supported,
            previous[:, TrialColumn.FOLD],
            previous[:, TrialColumn.ESTIMATE],
            use_compact,
            use_global,
            page,
            atypical,
        )
    )


def compare(x, y, seed=SEED):
    """Run five outer folds and restore the rows to the original domain order."""
    out = np.empty((len(y), len(TrialColumn)))
    for fold, (train, test) in enumerate(KFold(5, shuffle=True, random_state=seed).split(x), 1):
        out[test] = evaluate(x[train], y[train], x[test], seed + fold, fold)
    return out


def snapshot():
    index = load(INDEX)["rows"]
    data = load(REGIONAL)
    if data["month"] != "2026-11" or data["markets"] != list(DIGEST):
        raise ValueError("Wrong regional snapshot")

    missing_region = [0] * len(data["fields"])

    def raw(domain):
        return monthly.features(index[domain], data["rows"].get(domain, missing_region))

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
    _, orders, _ = model.full.predict(q)
    for domain, result, order in zip(domains, trial, orders, strict=True):
        parity[domain] = dict(
            updated=bool(result[TrialColumn.UPDATED]),
            atypical=bool(result[TrialColumn.ATYPICAL]),
            values=np.exp(result[AUDIT_VALUES]).tolist(),
            peers=[sites[i].domain for i in order[:3]],
        )
    write_json(ROOT / "live/test/fixtures/lean.json", parity)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        export_model()
