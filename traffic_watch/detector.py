"""Causal forecasters and split-calibrated, two-sided alert bands."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from sklearn.ensemble import HistGradientBoostingRegressor

from .config import Evaluation

WARMUP = 12
Vector = NDArray[np.float64]


@dataclass(frozen=True)
class Features:
    matrix: Vector
    seasonal: Vector
    aligned: Vector
    level: Vector


@dataclass(frozen=True)
class Forecaster:
    label: str
    predict: Callable[[Vector, Features, slice], Vector]


@dataclass(frozen=True)
class Band:
    lower: Vector
    upper: Vector
    alerts: NDArray[np.bool_]


@dataclass(frozen=True)
class Prediction:
    expected: Vector
    bands: dict[float, Band]


def make_features(values, epochs, fit_end) -> Features:
    step = float(np.median(np.diff(epochs[:fit_end])))
    day = max(1, round(86400 / step))
    index = np.arange(len(values))
    prior = values[np.maximum(0, index - 1)]
    recent = [values[np.maximum(0, index - lag)] for lag in (1, 2, 3, 6, 12)]
    cumulative_sum = np.r_[0.0, np.cumsum(values)]
    seasonal_candidates = []
    for lag in (day, day * 2, day * 3):
        lagged = np.where(index >= lag, values[np.maximum(0, index - lag)], prior)
        seasonal_candidates.append(lagged)
    seasonal = np.median(seasonal_candidates, axis=0)
    rolling = []
    for width in (6, 24, day):
        start = np.maximum(index - width, 0)
        rolling.append(
            (cumulative_sum[index] - cumulative_sum[start]) / np.maximum(index - start, 1)
        )
    calendar = []
    for period in (86400, 7 * 86400):
        phase = 2 * np.pi * (epochs % period) / period
        calendar.extend((np.sin(phase), np.cos(phase)))
    columns = [*recent, *seasonal_candidates, seasonal, *rolling, *calendar]
    # Anchor each daily lag to wall time even when a source drops samples.
    aligned = []
    for days in (1, 2, 3, 7):
        target = epochs - days * 86400
        positions = np.searchsorted(epochs, target, side="right") - 1
        safe = np.maximum(positions, 0)
        available = (positions >= 0) & (target - epochs[safe] < step)
        aligned.append(np.where(available, values[safe], np.nan))

    # Only earlier observations enter the robust local level.
    history = np.stack([values[np.maximum(0, index - lag)] for lag in range(1, 7)])
    level = np.median(history, axis=0)
    residual_features = [column - level for column in (*recent, *aligned, *rolling)]
    residual_features.extend([level, *calendar])
    return Features(np.column_stack(columns), seasonal, np.column_stack(residual_features), level)


def fixed_center(training_values, features, _fit):
    return np.full(len(features.matrix), np.median(training_values))


def seasonal_center(_values, features, _fit):
    return features.seasonal


def boosted_center(training_values, matrix, fit):
    estimator = HistGradientBoostingRegressor(
        loss="absolute_error",
        max_iter=85,
        max_leaf_nodes=15,
        min_samples_leaf=16,
        l2_regularization=0.15,
        random_state=42,
        early_stopping=False,
    )
    estimator.fit(matrix[fit], training_values)
    return estimator.predict(matrix)


def ml_center(training_values, features, fit):
    return boosted_center(training_values, features.matrix, fit)


def residual_center(training_values, features, fit):
    residual = training_values - features.level[fit]
    return features.level + boosted_center(residual, features.aligned, fit)


FORECASTERS = {
    "fixed": Forecaster("固定阈值", fixed_center),
    "seasonal": Forecaster("周期基线", seasonal_center),
    "ml": Forecaster("梯度提升", ml_center),
    "residual": Forecaster("残差提升", residual_center),
}


def calibrate(
    logged: Vector, center: Vector, calibration: slice, quantiles: tuple[float, ...]
) -> Prediction:
    if center.shape != logged.shape or np.any(~np.isfinite(center)):
        raise ValueError("Forecasters must return one finite prediction per observation")
    bias = np.median((logged - center)[calibration])
    center = np.maximum(0.0, center + bias)
    score = np.abs(logged - center)
    bands = {}
    for quantile in quantiles:
        radius = np.quantile(score[calibration], quantile, method="higher")
        bands[quantile] = Band(
            lower=np.expm1(np.maximum(0.0, center - radius)),
            upper=np.expm1(center + radius),
            alerts=score > radius + 1e-10,
        )
    return Prediction(np.expm1(center), bands)


def fit_bands(values, epochs, policy: Evaluation) -> tuple[int, dict[str, Prediction]]:
    """Return predictions per timestamp. Fit and calibration only use their prior time blocks."""
    values = np.asarray(values, dtype=float)
    epochs = np.asarray(epochs, dtype=np.int64)
    if (
        values.ndim != 1
        or values.shape != epochs.shape
        or len(values) < 100
        or np.any(~np.isfinite(values))
        or np.any(values < 0)
        or np.any(np.diff(epochs) <= 0)
    ):
        raise ValueError("Expected at least 100 aligned, ordered, nonnegative observations")
    fit_end = int(policy.fit_fraction * len(values))
    calibration_end = int(
        round(policy.fit_fraction + policy.calibration_fraction, 12) * len(values)
    )
    fit, calibration = slice(WARMUP, fit_end), slice(fit_end, calibration_end)
    logged = np.log1p(values)
    features = make_features(logged, epochs, fit_end)
    methods = {}
    for key in policy.methods:
        center = FORECASTERS[key].predict(logged[fit], features, fit)
        methods[key] = calibrate(logged, center, calibration, policy.quantiles)
    return calibration_end, methods
