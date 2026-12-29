"""V43 sensitivity analysis for sparse sites assigned a single group estimate.

The sparse group alone is too small to support fitted slopes. Borrow slopes
from mapped sites while leaving the two group levels unpenalized. Never use
the target's traffic, include a related domain, or infer a missing sitemap.
"""

from math import exp, log

import numpy as np

from . import cold_reference, small_capacity, small_site

MODEL = "v43-shared-slopes"
RADIUS = log(1.8)


def shared_fit(features, rows):
    """Return a trial point or None when the declared support is absent."""
    sparse = [p for p in rows if p.landing]
    if not 4 <= len(sparse) < small_site.MIN_FEATURE_PEERS:
        return None
    shared = [p for p in rows if all(x is not None for x in p.features[:4])]
    group = np.array([p.landing for p in shared], dtype=bool)
    if sum(group) < 3 or sum(~group) < small_site.MIN_FEATURE_PEERS:
        return None
    # Recency is usually absent on these sites. Drop it on both sides.
    values = np.array([p.features[:4] for p in shared], dtype=float)
    target = np.asarray(features[:4], dtype=float)
    if not np.isfinite(target).all() or not np.isfinite(values).all():
        raise ValueError("Expected finite map and link features")
    y = np.log([p.response for p in shared])
    center = np.median(values, axis=0)
    design = np.column_stack((~group, group, values - center))
    beta = np.r_[np.median(y[~group]), np.median(y[group]), np.zeros(4)]
    penalty = np.diag([0.0, 0.0, 2.0, 2.0, 2.0, 2.0])
    for _ in range(48):
        error = np.maximum(1e-12, np.abs(y - design @ beta))
        weight = np.minimum(1, RADIUS / error)
        left = design.T * weight
        updated = np.linalg.solve(left @ design + penalty, left @ y)
        change = np.max(np.abs(updated - beta))
        beta = updated
        if change < 1e-8:
            break

    # Unmapped sparse peers still inform the original group center. Use the
    # same fit as V37 and apply the adjustment bound before integer rounding.
    original = small_site.fit(sparse).predict(features)
    bounds = values[group]
    clipped = np.clip(target, bounds.min(axis=0), bounds.max(axis=0))
    raw = beta[1] + (clipped - center) @ beta[2:]
    adjustment = raw - log(original)
    shift = min(RADIUS, max(-RADIUS, adjustment))
    return dict(
        model=MODEL,
        estimate=max(1, round(original * exp(shift))),
        sparseMaps=int(sum(group)),
        otherMaps=int(sum(~group)),
        clipped=bool(np.any(clipped != target)),
        bounded=bool(shift != adjustment),
    )


def forecast(host, home, snapshot, *, exclude=()):
    """Use only aggregate features from the same home and sitemap capture."""
    if snapshot is None:
        return None
    sparse, features = small_capacity.features(home, snapshot)
    if not sparse:
        return None
    pool = cold_reference.peers(host, exclude=exclude)
    return shared_fit(features, list(pool.values()))
