"""Rebuild optional CPU model predictions. No checkpoint is included in the app."""

import argparse
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.linear_model import QuantileRegressor, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .daily_model import catboost, export_daily
from .io import write_json
from .precision_cases import tasks
from .precision_sources import digest
from .signal_sources import STUDIES

CHECKPOINT = "tabicl-regressor-v2-20260212.ckpt"
SHA256 = "0db9cb538f114e79026bf08f45f41ad8dd7ad2de2aaca9a5ca8cd3bd9748ae7a"
MODEL_URL = (
    "https://huggingface.co/jingang/TabICL/resolve/4dcd344ece2c00be9e831fdd35bed57b5ad83e19/"
    + CHECKPOINT
)


def predict(task, model, *, original=False):
    columns = task.original_columns if original else task.train_x.shape[1]
    pred = np.full(len(task.rows), np.nan)
    for tr, te in task.folds:
        if np.intersect1d(tr, te).size or np.any(np.isfinite(pred[te])):
            raise ValueError("Overlapping fold")
        model.fit(task.train_x[tr, :columns], task.target[tr])
        pred[te] = model.predict(task.test_x[te, :columns])
    if not np.all(np.isfinite(pred)):
        raise ValueError("Incomplete predictions")
    return np.maximum(1, np.rint(np.exp(pred + task.offset))).astype(int).tolist()


def simple(task):
    models = {
        "ridge": make_pipeline(StandardScaler(), Ridge(alpha=5.0)),
        "robust": make_pipeline(StandardScaler(), QuantileRegressor(alpha=0.02, quantile=0.5)),
        "trees": ExtraTreesRegressor(n_estimators=64, min_samples_leaf=5, random_state=42),
    }
    return {k: predict(task, m) for k, m in models.items()}


def advanced(task, path):
    from tabicl import TabICLRegressor

    cat = catboost()
    icl = TabICLRegressor(
        n_estimators=4,
        device="cpu",
        model_path=path,
        allow_auto_download=False,
        n_jobs=2,
        random_state=42,
    )
    return dict(
        inputs=task.fingerprint(),
        predictions=dict(
            cat=predict(task, cat),
            iclOriginal=predict(task, icl, original=True),
            icl=predict(task, icl),
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path, help=MODEL_URL)
    args = parser.parse_args()
    if digest(args.checkpoint) != SHA256:
        raise ValueError("Unverified model checkpoint")
    import torch

    torch.set_num_threads(2)
    out = {}
    for task in tasks():
        out[task.name] = advanced(task, args.checkpoint)
        if task.name == "cz":
            out["calculator"] = export_daily(task)
        print(task.name, len(task.rows), flush=True)
    write_json(STUDIES / "precision-models.json", out)


if __name__ == "__main__":
    main()
