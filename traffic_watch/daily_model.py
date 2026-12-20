"""Fit a separate browser calculator only after the temporal holdout has been scored."""

from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .io import write_json
from .precision_cases import window
from .sector_study import CZ_GROUPS
from .signal_sources import PUBLIC, STUDIES, load


def catboost():
    from catboost import CatBoostRegressor

    return CatBoostRegressor(
        depth=4,
        iterations=120,
        learning_rate=0.06,
        l2_leaf_reg=4,
        thread_count=1,
        verbose=False,
        allow_writing_files=False,
        random_seed=42,
    )


def export_daily(task):
    """The final two-window refit must never supply the accuracy table."""
    x = np.vstack((task.train_x, task.test_x))
    y = np.concatenate((task.target, np.log([r["pv"] / r["base"] for r in task.rows])))
    model = catboost().fit(x, y)
    with TemporaryDirectory() as folder:
        path = Path(folder) / "trees.json"
        model.save_model(str(path), format="json")
        data = load(path)
    scale, [bias] = data["scale_and_bias"]
    trees = []
    for tree in data["oblivious_trees"]:
        splits = tree["splits"]
        if not all(r["split_type"] == "FloatFeature" for r in splits):
            raise ValueError("Only numeric splits may be exported")
        trees.append(
            [[[r["float_feature_index"], r["border"]] for r in splits], tree["leaf_values"]]
        )
    samples = [
        r
        for r in load(STUDIES / "counter-days.json")["rows"]
        if all(r["days"]) and all(min(v) > 0 for v in r["days"])
    ]
    groups = sorted(set(CZ_GROUPS.values()))
    windows = [window(r["days"][-3:], CZ_GROUPS[r["sector"]]) for r in samples]
    values = model.predict(windows)
    examples = {}
    limits = {}
    for group in groups:
        series = [v for r in samples if CZ_GROUPS[r["sector"]] == group for v in r["days"]]
        limits[group] = np.max(series, axis=0).tolist()
        row = next(r for r in samples if CZ_GROUPS[r["sector"]] == group)
        examples[group] = dict(code=row["code"], days=row["days"][-3:])
    write_json(
        PUBLIC / "daily-model.json",
        dict(groups=groups, scale=scale, bias=bias, trees=trees, limits=limits, examples=examples),
    )
    return {
        r["code"]: max(1, round(r["days"][-1][1] * np.exp(value)))
        for r, value in zip(samples, values, strict=True)
    }
