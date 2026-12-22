"""A frozen URL-only challenger trained on the original November sitemap sample."""

import numpy as np

from .sitemap_month import fit_structure, structure


def prior_estimate(rows, target):
    """Shrink three log slopes toward equal weights before combining with V24."""
    features = np.log1p([structure(snapshot) for snapshot, _ in rows])
    labels = np.log([pv for _, pv in rows])
    centered = features - features.mean(axis=0)
    # With only ten training sites, a layout convention such as a new directory
    # per post can dominate the fitted equation. A unit total slope makes the
    # prior proportional when all three size indicators grow together.
    penalty = 10
    slopes = np.linalg.solve(
        centered.T @ centered + penalty * np.eye(3),
        centered.T @ (labels - labels.mean()) + penalty * np.full(3, 1 / 3),
    )
    x = np.log1p(structure(target))
    if "topics" in target:
        reduced = [target["topics"], target["parents"], target["links"]]
        x = (x + np.log1p(reduced)) / 2
    prior = labels.mean() + (x - features.mean(axis=0)) @ np.clip(slopes, 0, 1)
    return float(np.exp((prior + np.log(fit_structure(rows, target))) / 2))


def blind_pair(pool, host, snapshot):
    """No current, historical or alias counts from a test domain are allowed."""
    if host.removeprefix("www.") in {h.removeprefix("www.") for h in pool}:
        raise ValueError("Holdout overlaps the training pool")
    rows = list(pool.values())
    sizes = [s["pages"] for s, _ in rows]
    if not min(sizes) <= snapshot["pages"] <= max(sizes):
        return None
    return round(fit_structure(rows, snapshot)), round(prior_estimate(rows, snapshot))
