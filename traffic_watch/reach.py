"""URL-only domain comparisons. Labels are never used to match or score similarity."""

from dataclasses import dataclass
from hashlib import sha256

import numpy as np
from scipy.spatial.distance import cdist
from sklearn.model_selection import KFold, train_test_split

from .io import write_json
from .reach_sources import INDEX
from .sector_study import independent, radius
from .signal_sources import PUBLIC, STUDIES, load

K = 12
SCALE_K = 24
WEIGHTS = np.asarray([1, 0.6, 0.5, 0.35, 2, 1, 1.4, 0.8, 0.4, 0.4])
SEED = 42


def features(row):
    rank, harmonic, pr, hosts, *rest = row
    months, n, tier = rest[:6], rest[6], rest[7]
    if not n or not tier or not months[-1]:
        raise ValueError("Missing latest Chrome signals")
    return np.array(
        [
            np.log(rank or 2000000),
            np.log(harmonic),
            np.log(pr),
            np.log(hosts),
            np.log(months[-1]),
            np.log(n),
            np.log1p(np.mean(months)),
            np.log(1000000 / tier),
            np.log1p(months[-1]) - np.log1p(np.mean(months[:5])),
            np.count_nonzero(months),
        ]
    )


@dataclass
class Sample:
    domain: str
    group: str
    pv: int
    source: str


def cohorts(index):
    publishers = []
    for row in independent(load(STUDIES / "sectors.json")["fr"]["rows"]):
        if len(row["domains"]) != 1 or "graph" not in row or "chrome" not in row:
            continue
        name = row["domains"][0]
        if index[name][9] != row["chrome"][1] or index[name][10] != row["chrome"][0]:
            raise ValueError("Inconsistent origin counts")
        publishers.append(
            Sample(name, row["sector"], row["pv"], "https://www.acpm.fr" + row["path"])
        )
    gov = load(PUBLIC / "pv-cohort.json")
    us = [
        Sample(h, "us", r[4], "https://analytics.usa.gov/")
        for h, r in gov["rows"].items()
        if r[-1] and h in index
    ]
    all_names = [r.domain for r in publishers + us]
    if len(set(all_names)) != len(all_names) or len(
        {u.split(".")[-2] + "." + u.split(".")[-1] for u in all_names}
    ) != len(all_names):
        raise ValueError("Overlapping sample")
    return {"fr": publishers, "us": us}


def regression(z, y, *, ridge=3, delta=0.5):
    # Iteratively reweighted ridge, bounded influence beyond delta log units.
    x = np.column_stack([np.ones(len(z)), z])
    penalty = np.diag([0] + [ridge] * z.shape[1])
    weights = np.ones(len(x))
    for _ in range(30):
        a = x.T * weights
        coef = np.linalg.solve(a @ x + penalty, a @ y)
        weights = delta / np.maximum(delta, np.abs(x @ coef - y))
    return coef


def linear(z, coef):
    return z @ coef[1:] + coef[0]


class Model:
    def __init__(self, x, y, weights=WEIGHTS, anchor=None):
        self.anchor = anchor
        self.weights = weights
        self.mean = x.mean(axis=0)
        self.std = np.maximum(x.std(axis=0), 0.25)
        self.z = (x - self.mean) / self.std
        self.y = y
        self.coef = regression(self.z, y)
        if anchor is not None:
            # Limit the effect of covariates whose scales shift across markets.
            core = regression(self.z[:, :anchor], y)
            self.coef = 0.25 * self.coef
            self.coef[: len(core)] += 0.75 * core
        self.base = regression(self.z[:, :1], y)
        self.ch = regression(self.z[:, 4:6], y)
        self.density = float(np.quantile(self.match(self.z, True)[1], 0.95))

    def match(self, z, exclude_self=False):
        distance = cdist(z * self.weights, self.z * self.weights)
        if exclude_self:
            np.fill_diagonal(distance, np.inf)
        order = distance.argsort(axis=1, kind="stable")
        return order, np.take_along_axis(distance, order[:, K - 1 : K], axis=1).ravel()

    def predict(self, x):
        z = (x - self.mean) / self.std
        order, dist = self.match(z)
        ids = order[:, :K]
        trend = linear(z, self.coef)
        residual = self.y - linear(self.z, self.coef)
        correction = np.median(residual[ids], axis=1)
        # Bucketed-only inputs can produce hundreds of identical feature vectors.
        # Include the whole boundary tie instead of selecting by file order.
        if len(self.z) > K:
            boundary = np.linalg.norm((z - self.z[order[:, K]]) * self.weights, axis=1)
            for i in np.flatnonzero(np.isclose(boundary, dist, rtol=1e-12, atol=0)):
                radii = np.linalg.norm((self.z - z[i]) * self.weights, axis=1)
                correction[i] = np.median(residual[radii <= dist[i] * (1 + 1e-12)])
        return (
            {
                "rank": linear(z[:, :1], self.base),
                "chrome": linear(z[:, 4:6], self.ch),
                "trend": trend,
                "peers": np.median(self.y[ids], axis=1),
                "blend": trend + 0.5 * correction,
            },
            order,
            dist,
        )

    def widths(self, order):
        local = np.median(self.errors[order[:, :SCALE_K]], axis=1)
        return np.maximum(0.12, 0.5 * local + 0.5 * np.median(self.errors))

    def calibrate(self, x, y, seed):
        # Only fitting rows influence local scale. Calibration labels set one multiplier.
        self.errors = np.zeros(len(self.y))
        for tr, te in KFold(4, shuffle=True, random_state=seed).split(self.z):
            raw = self.z * self.std + self.mean
            pred = Model(raw[tr], self.y[tr], self.weights, self.anchor).predict(raw[te])[0][
                "blend"
            ]
            self.errors[te] = abs(pred - self.y[te])
        predictions, order, _ = self.predict(x)
        errors = np.abs(predictions["blend"] - y)
        self.factor = radius(errors / self.widths(order))
        self.fixed = radius(errors)

    def check(self, x):
        pred, order, distance = self.predict(x)
        spread = self.factor * self.widths(order)
        return pred, spread, distance <= self.density

    def params(self):
        return dict(center=self.mean.tolist(), scale=self.std.tolist(), coef=self.coef.tolist())


class Cross:
    """Cross-validation+ over training domains. Each residual uses the paired fold's query."""

    def __init__(self, x, y, seed, weights=WEIGHTS, anchor=None):
        self.full = Model(x, y, weights, anchor)
        self.folds = []
        for tr, te in KFold(5, shuffle=True, random_state=seed).split(x):
            model = Model(x[tr], y[tr], weights, anchor)
            errors = np.abs(y[te] - model.predict(x[te])[0]["blend"])
            self.folds.append((model, tr, errors))

    def predict(self, x):
        points = []
        lower = []
        upper = []
        for model, _, errors in self.folds:
            p = model.predict(x)[0]["blend"]
            points.append(p)
            lower.append(p[:, None] - errors)
            upper.append(p[:, None] + errors)
        i = int(0.1 * (len(self.full.y) + 1)) - 1
        lo = np.sort(np.hstack(lower), axis=1)[:, i]
        hi = np.sort(np.hstack(upper), axis=1)[:, -1 - i]
        return np.median(points, axis=0), lo, hi

    def export(self, samples):
        return dict(
            **self.full.params(),
            density=self.full.density,
            names=[s.domain for s in samples],
            pv=[s.pv for s in samples],
            sources=[s.source for s in samples],
            folds=[
                dict(**m.params(), train=tr.tolist(), errors=errors.tolist())
                for m, tr, errors in self.folds
            ],
        )


def fit(samples, index, seed):
    tr, ca = train_test_split(np.arange(len(samples)), test_size=0.25, random_state=seed)
    x = np.stack([features(index[s.domain]) for s in samples])
    y = np.log([s.pv for s in samples])
    model = Model(x[tr], y[tr])
    model.calibrate(x[ca], y[ca], seed)
    return model, Cross(x, y, seed)


def score(errors):
    return dict(
        median=round(float(np.exp(np.median(errors))), 4),
        p90=round(float(np.exp(np.quantile(errors, 0.9))), 4),
        within2=round(float(np.mean(errors <= np.log(2))), 5),
    )


def summarize(records):
    y = np.log([r["actual"] for r in records])
    errors = {k: abs(y - np.log([r["methods"][k] for r in records])) for k in records[0]["methods"]}
    result = dict(count=len(y), metrics={k: score(v) for k, v in errors.items()})
    for key in ("spread", "fixed"):
        widths = np.array([r[key] for r in records])
        result[key] = dict(
            coverage=round(float(np.mean(errors["blend"] <= widths)), 5),
            factor=round(float(np.exp(np.median(widths))), 4),
        )
    lo, hi = np.array([r["bounds"] for r in records]).T
    result["cv"] = dict(
        coverage=round(float(np.mean((y >= np.log(lo)) & (y <= np.log(hi)))), 5),
        factor=round(float(np.median(np.sqrt(hi / lo))), 4),
    )
    rng = np.random.default_rng(SEED)
    draw = rng.integers(len(y), size=(3000, len(y)))
    for ref in ("rank", "trend", "chrome", "transfer"):
        delta = np.median(errors["cv"][draw], axis=1) - np.median(errors[ref][draw], axis=1)
        result["vs" + ref] = np.exp(np.quantile(delta, [0.025, 0.975])).round(4).tolist()
    return result


def verify(samples, test, model, other, index, fold):
    x = np.stack([features(index[samples[i].domain]) for i in test])
    model, cross = model
    pred, spread, _ = model.check(x)
    pred["cv"], lo, hi = cross.predict(x)
    support = cross.full.predict(x)[2] <= cross.full.density
    pred["transfer"] = other.predict(x)[0]
    return [
        dict(
            domain=samples[i].domain,
            sector=samples[i].group,
            actual=samples[i].pv,
            source=samples[i].source,
            fold=fold,
            near=bool(support[j]),
            spread=float(spread[j]),
            fixed=model.fixed,
            bounds=[float(np.exp(lo[j])), float(np.exp(hi[j]))],
            methods={k: float(np.exp(v[j])) for k, v in pred.items()},
        )
        for j, i in enumerate(test)
    ]


def evaluate(samples, index, other, seed):
    records = []
    for fold, (tr, te) in enumerate(KFold(5, shuffle=True, random_state=seed).split(samples), 1):
        model = fit([samples[i] for i in tr], index, seed + fold)
        records.extend(verify(samples, te, model, other, index, fold))
    return records


def paired_legacy(records):
    old = {r["series_id"]: r for r in load(STUDIES / "precision-results.json")["fr"]["rows"]}
    if len(old) != len(records) or any(old[r["domain"]]["pv"] != r["actual"] for r in records):
        raise ValueError("Historical comparison must use exactly the same targets")
    previous = np.abs([np.log(old[r["domain"]]["ensemble"] / r["actual"]) for r in records])
    current = np.abs([np.log(r["methods"]["cv"] / r["actual"]) for r in records])
    draw = np.random.default_rng(SEED).integers(len(records), size=(5000, len(records)))
    diff = np.median(current[draw], axis=1) - np.median(previous[draw], axis=1)
    return dict(
        previous=score(previous),
        current=score(current),
        wins=int(np.sum(current < previous)),
        ratio95=np.exp(np.quantile(diff, [0.025, 0.975])).round(5).tolist(),
    )


def run():
    index = load(INDEX)["rows"]
    sets = cohorts(index)
    models = {key: fit(samples, index, SEED) for key, samples in sets.items()}
    report = {}
    study = {}
    for key, samples in sets.items():
        other = models["us" if key == "fr" else "fr"][1]
        records = evaluate(samples, index, other, SEED)
        stats = summarize(records)
        stats["near"] = summarize([r for r in records if r["near"]])
        stats["seeds"] = {
            str(seed): summarize(evaluate(samples, index, other, seed))["metrics"]
            for seed in [7, 17, 2024, 2026]
        }
        if key == "fr":
            stats["legacy"] = paired_legacy(records)
            pro = [i for i, s in enumerate(samples) if s.group == "pro"]
            public = [s for s in samples if s.group == "gp"]
            rule = fit(public, index, SEED)
            held = verify(samples, pro, rule, other, index, 0)
            report["professional"] = dict(summary=summarize(held), records=held)
        study[key] = dict(summary=stats, records=records)
        print(key, len(samples), stats["metrics"]["cv"], stats["cv"], stats["vsrank"])
    report.update(study)
    meta = dict(
        k=K,
        size=len(index),
        china=sum(h.endswith(".cn") for h in index),
        universities=sum(h.endswith(".edu.cn") for h in index),
        weights=WEIGHTS.tolist(),
        digest=sha256(INDEX.read_bytes()).hexdigest(),
        models={k: m.export(sets[k]) for k, (_, m) in models.items()},
        summary={k: v["summary"] for k, v in report.items()},
        known=[r.domain for s in sets.values() for r in s],
    )
    checks = {}
    for h in ("36kr.com", "jd.com", "douban.com", "v2ex.com", "seu.edu.cn", "pku.edu.cn"):
        x = features(index[h])[None, :]
        checks[h] = {}
        for k, (_, c) in models.items():
            point, lo, hi = c.predict(x)
            _, order, dist = c.full.predict(x)
            checks[h][k] = dict(
                values=np.exp([point[0], lo[0], hi[0]]).tolist(),
                near=bool(dist[0] <= c.full.density),
                peers=[sets[k][i].domain for i in order[0, :3]],
            )
    write_json(STUDIES / "reach-results.json", dict(report=report, model=meta, checks=checks))
    write_json(PUBLIC / "reach-model.json", meta)
    write_json(
        PUBLIC / "reach-summary.json",
        {
            k: dict(count=s["count"], metrics=s["metrics"], cv=s["cv"])
            for k, s in meta["summary"].items()
        },
    )


if __name__ == "__main__":
    run()
