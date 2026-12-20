"""Calibrate single-host page depth from DAP without mixing sibling domains."""

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.model_selection import GroupKFold

from .io import write_json
from .pv_ensemble import scores

# Log-volume bins. Pool the sparse upper tail rather than fitting an extreme point.
KNOTS = np.arange(7) + 0.5


def bands(visits):
    return np.minimum(np.floor(np.log10(visits)).astype(int), len(KNOTS) - 1)


def fit(visits, depth):
    level = bands(visits)
    mid = np.median(depth)
    return np.array(
        [
            np.median(depth[level == i]) if np.sum(level == i) >= 30 else mid
            for i in range(len(KNOTS))
        ]
    )


def interpolate(visits, values):
    return np.interp(np.log10(visits), KNOTS, values)


def holdout(visits, depth, groups):
    base, local = np.empty_like(depth, dtype=float), np.empty_like(depth, dtype=float)
    folds = GroupKFold(5).split(visits, groups=groups)
    for train, test in folds:
        base[test] = np.median(depth[train])
        local[test] = interpolate(visits[test], fit(visits[train], depth[train]))
    return base, local


def calibrate(visits, errors):
    level = bands(visits)

    def radius(e):
        return np.quantile(e, 0.90, method="higher")

    return np.array(
        [
            radius(errors[level == i]) if np.sum(level == i) >= 30 else radius(errors)
            for i in range(len(KNOTS))
        ]
    )


def build(snapshot):
    hosts = sorted(snapshot["hosts"])
    if not all(host.endswith(".gov") and len(host.split(".")) >= 2 for host in hosts):
        raise ValueError("Expected validated federal .gov hosts")
    groups = np.array([".".join(h.split(".")[-2:]) for h in hosts])
    visits, views = np.array([snapshot["hosts"][h][:2] for h in hosts], dtype=float).T
    if len(set(groups)) < 30 or not np.all(
        np.isfinite(visits + views) & (visits > 0) & (views > 0)
    ):
        raise ValueError("Incomplete DAP cohort")
    depth = np.log(views / visits)
    base, local = holdout(visits, depth, groups)
    limits = np.empty_like(depth)
    for train, test in GroupKFold(5).split(visits, groups=groups):
        _, inner = holdout(visits[train], depth[train], groups[train])
        q = calibrate(visits[train], np.abs(depth[train] - inner))
        limits[test] = q[bands(visits[test])]
    errors = np.abs(depth - local)
    return {
        "start": snapshot["start"],
        "end": snapshot["end"],
        "n": len(hosts),
        "roots": len(set(groups)),
        "min": int(min(visits)),
        "max": int(max(visits)),
        "baseline": scores(np.abs(depth - base)),
        "local": scores(errors),
        "coverage": round(float(np.mean(errors <= limits)), 4),
        "logDepth": fit(visits, depth).tolist(),
        "radius": calibrate(visits, errors).tolist(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    model = build(json.loads((args.directory / "dap.json").read_text()))
    write_json(args.directory / "host-depth.json", model)
    print(model)
