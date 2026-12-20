"""Create matched fold assignments for three different PV prediction problems."""

import hashlib
import math
from dataclasses import dataclass
from statistics import median

import numpy as np
from sklearn.model_selection import KFold, train_test_split

from .cn_common import level, root
from .domestic import features, host, supported
from .io import json_bytes
from .sector_study import CZ_GROUPS, independent, public_features
from .signal_sources import ROOT, STUDIES, load
from .signal_study import regions


@dataclass
class Task:
    name: str
    rows: list
    # Training and evaluation matrices differ only for next-day forecasts.
    train_x: np.ndarray
    test_x: np.ndarray
    target: np.ndarray
    offset: np.ndarray
    folds: list
    original_columns: int

    def fingerprint(self):
        inputs = [
            self.name,
            self.original_columns,
            [r["series_id"] for r in self.rows],
            [[a.tolist(), b.tolist()] for a, b in self.folds],
        ]
        digest = hashlib.sha256(json_bytes(inputs))
        for array in (self.train_x, self.test_x, self.target, self.offset):
            digest.update(np.round(array, 10).astype("<f8").tobytes())
        return digest.hexdigest()


def portals(extra):
    archive = load(ROOT / "data/china/reports.json")
    network = load(STUDIES / "features.json")["cn"]
    history = load(ROOT / "data/china/signals.json")["ranks"]
    old = {r["host"]: r for r in load(STUDIES / "domestic-holdouts.json") if "supported" in r}
    rows = []
    matrix = []
    for r in archive:
        if (
            r["year"] != 2025
            or r["kind"] != "portal"
            or not level(r["site"])
            or not network.get(r["host"])
        ):
            continue
        key = host(r)
        prior = old[key]
        row = dict(
            r,
            **network[r["host"]],
            series_id=key,
            base=prior["estimate"],
            eligible=prior["supported"],
        )
        rows.append(row)
        ranks = [v for v in history.get(root(r), [[], []])[0] if v]
        count, a, b = extra["scale"][key]
        matrix.append(
            features(row)
            + [
                int(row["site"][:2] in {"11", "12", "31", "50"}),
                math.log1p(count),
                math.log(a),
                math.log(b),
                len(ranks),
                math.log(median(ranks) if ranks else 2e6),
            ]
        )
    folds = list(regions(rows))
    for tr, te in folds:
        others = [rows[i] for i in tr]
        for j in te:
            if rows[j]["eligible"] != supported(others, rows[j]):
                raise ValueError("Changed portal scope")
    x = np.array(matrix)
    return Task("cn", rows, x, x, np.log([r["pv"] for r in rows]), np.zeros(len(rows)), folds, 3)


def publishers(extra):
    ranks = extra["france"]["ranks"]
    base = load(STUDIES / "sector-predictions.json")["public"]["records"]
    rows = []
    matrix = []
    for r in independent(load(STUDIES / "sectors.json")["fr"]["rows"]):
        if len(r["domains"]) != 1 or "graph" not in r or "chrome" not in r:
            continue
        key = r["domains"][0]
        old = base[r["path"]]
        rows.append(
            dict(
                series_id=key,
                pv=r["pv"],
                path=r["path"],
                base=old["local"][0],
                fold=old["fold"],
                eligible=True,
            )
        )
        matrix.append(
            [
                *public_features(r["chrome"], r["graph"]),
                int(r["sector"] == "gp"),
                math.log(ranks.get(key, 2e6)),
            ]
        )
    folds = []
    for fold, (tr, te) in enumerate(KFold(5, shuffle=True, random_state=42).split(rows), 1):
        # Exactly the same proper training subset as the previous publisher experiment.
        proper, _ = train_test_split(
            tr, test_size=max(9, math.ceil(len(tr) / 4)), random_state=42 + fold
        )
        if any(rows[i]["fold"] != fold for i in te):
            raise ValueError("Publisher fold mismatch")
        folds.append((proper, te))
    x = np.array(matrix)
    return Task("fr", rows, x, x, np.log([r["pv"] for r in rows]), np.zeros(len(rows)), folds, 5)


def window(days, sector):
    if len(days) != 3:
        raise ValueError("Expected three past days")
    visits, views = np.log(np.array(days)).T
    return [
        views[-1],
        views[-2],
        views[-3],
        *visits,
        *(views - visits),
        views[-1] - views[-2],
        views[-2] - views[-3],
        *(int(v == sector) for v in sorted(set(CZ_GROUPS.values()))),
    ]


def counters():
    data = load(STUDIES / "counter-days.json")
    rows = []
    before = []
    after = []
    target = []
    offset = []
    for r in data["rows"]:
        days = r["days"]
        if len(days) != 5 or not all(days) or any(min(v) <= 0 for v in days):
            continue
        group = CZ_GROUPS[r["sector"]]
        rows.append(
            dict(
                series_id=r["code"],
                host=r["host"],
                pv=days[4][1],
                base=days[3][1],
                group=group,
                eligible=True,
            )
        )
        before.append(window(days[:3], group))
        after.append(window(days[1:4], group))
        target.append(math.log(days[3][1] / days[2][1]))
        offset.append(math.log(days[3][1]))
    parents = [".".join(r["host"].split(".")[-2:]) for r in rows]
    if len(parents) != len(set(parents)):
        raise ValueError("Overlapping counter groups")
    folds = list(KFold(5, shuffle=True, random_state=42).split(rows))
    return Task(
        "cz", rows, np.array(before), np.array(after), np.array(target), np.array(offset), folds, 3
    )


def tasks():
    extra = load(STUDIES / "precision-inputs.json")
    return [portals(extra), publishers(extra), counters()]
