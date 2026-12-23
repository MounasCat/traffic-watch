"""Publisher PV using the share of homepage signals outside the strongest market."""

from hashlib import sha256

import numpy as np
from sklearn.model_selection import KFold

from . import lean, monthly
from .lean import Feature, TrialColumn
from .reach import SEED
from .regional_sources import REGIONAL
from .signal_sources import load


class MarketModel(lean.Compact):
    """Keep the original support geometry. Only the robust regression changes."""

    @staticmethod
    def design(x):
        if x.shape[1] != len(Feature) + 1:
            raise ValueError("Expected the original signals and log off-peak home weight")
        heat = x[:, Feature.GLOBAL_HEAT]
        home = x[:, Feature.REGIONAL_HOME]
        peak = x[:, Feature.PEAK_MARKET_HEAT]
        # The strongest market for the whole domain may differ from the
        # strongest one for the homepage. Subtract the latter before logging.
        gaps = np.column_stack((heat - home, heat - peak, x[:, -1] - home))
        return np.column_stack((lean.design(x), gaps.clip(-3, 3)))

    @staticmethod
    def coefficients(a, y):
        # Limit the influence of unusually high browsing depth. The intercept
        # stays unpenalized and every fold fits its own centering and scale.
        return lean.coefficients(a, y, ridge=1, delta=0.25)


def snapshot():
    groups, old_features = lean.snapshot()
    table = load(REGIONAL)
    home = table["fields"].index("homeWeight")
    peak = table["fields"].index("homePeak")

    def raw(domain):
        signals = table["rows"].get(domain)
        other = 0 if not signals else signals[home] - signals[peak]
        if other < 0:
            raise ValueError("Homepage peak exceeds total weight")
        return np.r_[old_features(domain), np.log1p(other)]

    return groups, raw


def evaluate(x, y, query, seed, fold):
    """Pair new and previous estimates for the same test domains and routes."""
    previous = lean.evaluate(x[:, :-1], y, query[:, :-1], seed, fold)
    trial = previous.copy()
    trial[:, TrialColumn.BASELINE] = previous[:, TrialColumn.ESTIMATE]
    use = previous[:, TrialColumn.UPDATED].astype(bool)
    prediction = MarketModel(x, y, seed).predict(query[use])
    trial[use, lean.AUDIT_VALUES] = prediction
    trial[use, lean.PAGE_VALUES] = prediction
    return trial


def compare(x, y, seed=SEED):
    """Outer folds hold out a whole domain, including its calibration residual."""
    trial = np.empty((len(x), len(TrialColumn)))
    for fold, (train, test) in enumerate(KFold(5, shuffle=True, random_state=seed).split(x), 1):
        trial[test] = evaluate(x[train], y[train], x[test], seed + fold, fold)
    return trial


def export_model(x, y, sites, raw):
    # Peer selection is fixed at 18 dimensions in Python and JavaScript.
    geometry, _ = monthly.fit(x[:, :-1], y, SEED)
    packed = MarketModel(x, y, SEED).export(geometry, sites)
    packed["core"] = [int(column) for column in lean.CORE]
    packed["digest"] = sha256(REGIONAL.read_bytes()).hexdigest()
    domains = [
        "v2ex.com",
        "36kr.com",
        "douban.com",
        "pku.edu.cn",
        "seu.edu.cn",
        "jd.com",
        "acfun.cn",
        "4399.cn",
        "blcu.edu.cn",
    ]
    inputs = np.stack([raw(h) for h in domains])
    trial = evaluate(x, y, inputs, SEED, 0)
    _, orders, _ = geometry.full.predict(inputs[:, :-1])
    parity = {}
    for domain, result, order in zip(domains, trial, orders, strict=True):
        parity[domain] = dict(
            updated=bool(result[TrialColumn.UPDATED]),
            atypical=bool(result[TrialColumn.ATYPICAL]),
            values=np.exp(result[lean.AUDIT_VALUES]).tolist(),
            peers=[sites[i].domain for i in order[:3]],
        )
    return packed, parity
