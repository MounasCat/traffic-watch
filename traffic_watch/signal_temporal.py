"""Backtest lagged publication counts without using target-year features or same-region training."""

from collections import defaultdict
from math import exp

import numpy as np
from threadpoolctl import threadpool_limits

from .cn_common import root
from .cn_sectors import validate
from .cn_transfer import cold_features
from .io import write_json
from .signal_sources import PUBLIC, ROOT, STUDIES, load
from .signal_study import fit_split, summary


def transitions(reports):
    validate(reports)

    def key(row):
        return row["site"], row["host"].removeprefix("www.")

    archive = {(key(row), row["year"]): row for row in reports}
    result = []
    for current in reports:
        previous = archive.get((key(current), current["year"] - 1))
        if previous and previous["posts"] is not None:
            result.append((previous, current))
    return result


def time_splits(pairs, year):
    groups = defaultdict(list)
    for i, (_, row) in enumerate(pairs):
        if row["year"] == year:
            groups[row["site"][:2]].append(i)
    for region, test in sorted(groups.items()):
        roots = {root(pairs[i][1]) for i in test}
        train = [
            i
            for i, (_, row) in enumerate(pairs)
            if row["year"] < year and region != row["site"][:2] and root(row) not in roots
        ]
        if not train:
            raise ValueError("No earlier cross-region training set")
        yield np.array(train), np.array(test)


def rolling(reports):
    pairs = transitions(reports)
    features = np.array([cold_features(previous, True) for previous, _ in pairs])
    posts = np.log1p([previous["posts"] for previous, _ in pairs])
    y = np.log([current["pv"] for _, current in pairs])
    earlier = np.log([previous["pv"] for previous, _ in pairs])
    results = {}
    for year in (2023, 2024, 2025):
        outputs = {key: np.full(len(y), np.nan) for key in ("base", "prior")}
        for train, test in time_splits(pairs, year):
            for key, x in [("base", features), ("prior", np.column_stack([features, posts]))]:
                outputs[key][test] = fit_split(x, y, train, test, True).mean(axis=0)
        outputs["lastPV"] = earlier
        ids = [i for i, (_, row) in enumerate(pairs) if row["year"] == year]
        if not all(np.isfinite(p[ids]).all() for p in outputs.values()):
            raise ValueError("Incomplete cross-year predictions")
        methods = summary(
            np.exp(y[ids]),
            {key: p[ids] for key, p in outputs.items()},
            [pairs[i][1]["site"] for i in ids],
        )
        rows = {
            pairs[i][1]["host"]: dict(
                pv=pairs[i][1]["pv"],
                priorPosts=pairs[i][0]["posts"],
                **{key: round(exp(p[i])) for key, p in outputs.items()},
            )
            for i in ids
        }
        results[str(year)] = dict(n=len(ids), methods=methods, rows=rows)
    return results


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        results = rolling(load(ROOT / "data/china/reports.json"))
    write_json(STUDIES / "temporal.json", results)
    write_json(
        PUBLIC / "signal-temporal.json",
        {year: dict(n=r["n"], methods=r["methods"]) for year, r in results.items()},
    )
