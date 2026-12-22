"""Retrospective US DAP estimates with fold-local shrinkage and asymmetric CV+.

The baseline, features and support geometry stay in reach and regional. This
module learns only the extra regressions and scores needed for the US overlay.
"""

from dataclasses import dataclass

import numpy as np
from sklearn.model_selection import KFold

from .lean import Feature
from .reach import SEED, WEIGHTS, Cross, Model, linear, regression
from .regional import weights

PENALTIES = (3, 10, 30)
DNS_CAP = 20  # A rank better than 50,000 contributes no further anchor weight.
US_WEIGHTS = weights("us")


def anchor(x):
    """Log geometric mean of Chrome heat and capped main-site DNS popularity."""
    # regional.vector uses log1p(1e6/rank) with a missing-rank default of 2e6.
    dns = np.expm1(x[:, Feature.DNS_HOME_RANK])
    return 0.5 * (x[:, Feature.GLOBAL_HEAT] + np.log(np.minimum(DNS_CAP, dns)))


def blend(model, coef, query, *, baseline=None):
    # The anchor is an offset, not an absolute PV conversion. Fit the remaining
    # log PV, including an unpenalized intercept, on the same 14 signals.
    z = (query - model.mean) / model.std
    adjusted = anchor(query) + linear(z, coef)
    if baseline is None:
        baseline = model.predict(query)[0]["blend"]
    return 0.5 * (baseline + adjusted)


def lower_scale(residuals):
    """Widen the low side when positive log prediction errors dominate."""
    # Positive prediction errors place the target below the point. Shrink the
    # ratio toward one and cap it to limit the influence of a few tiny counts.
    over = np.maximum(residuals, 0).sum()
    under = np.maximum(-residuals, 0).sum()
    if over <= under:
        return 1.0
    return 2.0 if under == 0 else min(2.0, float(np.sqrt(over / under)))


def tune(x, y, seed):
    """Choose ridge strength and tail scale without seeing calibration labels."""
    errors = np.empty((len(x), len(PENALTIES)))
    for train, test in KFold(4, shuffle=True, random_state=seed).split(x):
        model = Model(x[train], y[train], US_WEIGHTS, len(WEIGHTS))
        target = y[train] - anchor(x[train])
        baseline = model.predict(x[test])[0]["blend"]
        for j, penalty in enumerate(PENALTIES):
            coef = regression(model.z, target, ridge=penalty)
            errors[test, j] = blend(model, coef, x[test], baseline=baseline) - y[test]
    best = int(np.argmin(np.abs(errors).mean(axis=0)))
    return PENALTIES[best], lower_scale(errors[:, best])


@dataclass
class Fold:
    model: Model
    coef: np.ndarray
    penalty: int
    scale: float
    residuals: np.ndarray

    def scores(self, symmetric=False):
        # A record below its prediction needs a low-side radius scale * score.
        # A record above its prediction needs a high-side radius of score.
        scale = 1.0 if symmetric else self.scale
        return scale, np.maximum(self.residuals / scale, -self.residuals)


class Calibrated:
    """Keep each query prediction paired with its own held-out residuals."""

    def __init__(self, x, y, seed=SEED):
        self.baseline = Cross(x, y, seed, US_WEIGHTS, len(WEIGHTS))
        self.folds = []
        for model, train, _ in self.baseline.folds:
            held = np.ones(len(y), dtype=bool)
            held[train] = False
            penalty, scale = tune(x[train], y[train], seed)
            coef = regression(model.z, y[train] - anchor(x[train]), ridge=penalty)
            residuals = blend(model, coef, x[held]) - y[held]
            self.folds.append(Fold(model, coef, penalty, scale, residuals))

    def predict(self, query, *, symmetric=False):
        """Return one row of log PV [estimate, lower, upper] per domain."""
        points, low, high = [], [], []
        for fold in self.folds:
            p = blend(fold.model, fold.coef, query)
            scale, scores = fold.scores(symmetric)
            points.append(p)
            low.append(p[:, None] - scale * scores)
            high.append(p[:, None] + scores)
        i = int(0.1 * (len(self.baseline.full.y) + 1)) - 1
        return np.column_stack(
            (
                np.median(points, axis=0),
                np.sort(np.hstack(low), axis=1)[:, i],
                np.sort(np.hstack(high), axis=1)[:, -1 - i],
            )
        )

    def export(self):
        # The browser reuses each regional fold's centering, scaling and peers.
        return dict(
            dnsCap=DNS_CAP,
            folds=[
                dict(
                    coef=fold.coef.tolist(),
                    penalty=fold.penalty,
                    lowerScale=fold.scale,
                    scores=fold.scores()[1].tolist(),
                )
                for fold in self.folds
            ],
        )
