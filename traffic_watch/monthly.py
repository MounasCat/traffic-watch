"""Calendar-month PV from domain signals, with a multivariate support check."""

from hashlib import sha256

import numpy as np
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits

from .io import write_json
from .reach import SEED, Cross, K, cohorts
from .regional import records, summary, vector, weights
from .regional_sources import INDEX, REGIONAL
from .signal_sources import PUBLIC, ROOT, STUDIES, load

# Number of origins, total heat, strong markets and strongest market. No PV/visit inputs.
EXTRA = [0, 1, 4, 5]
BASE = len(weights("fr"))
W = np.r_[weights("fr"), np.ones(len(EXTRA))]


def features(row, region):
    return np.r_[vector("fr", row, region), np.log1p([region[i] for i in EXTRA])]


def leverage(model):
    # A site may be close on each marginal yet have an unusual mix of signals.
    z = model.full.z
    inverse = np.linalg.inv(z.T @ z + 3 * np.eye(z.shape[1]))
    limit = float(np.quantile(((z @ inverse) * z).sum(axis=1), 0.95))
    return inverse, limit


def apply(model, prior, query, fold):
    short = query[:, :BASE]
    old = np.column_stack(prior.predict(short))
    new = np.column_stack(model.predict(query))
    matrix, limit = leverage(model)
    z = (query - model.full.mean) / model.full.std
    near = model.full.predict(query)[2] <= model.full.density
    chosen = near & (((z @ matrix) * z).sum(axis=1) <= limit)
    supported = chosen | (prior.full.predict(short)[2] <= prior.full.density)
    points = np.where(chosen[:, None], new, old)
    return np.column_stack([points, supported, np.full(len(query), fold), old[:, 0], chosen])


def fit(x, y, seed):
    return Cross(x, y, seed, W), Cross(x[:, :BASE], y, seed, weights("fr"), 10)


def compare(x, y, seed):
    result = np.empty((len(y), 7))
    for fold, (train, test) in enumerate(KFold(5, shuffle=True, random_state=seed).split(x), 1):
        result[test] = apply(*fit(x[train], y[train], seed + fold), x[test], fold)
    return result


def report(y, trial):
    return dict(**summary(y, trial[:, 5], trial[:, :5]), updated=int(trial[:, 6].sum()))


def run():
    index = load(INDEX)["rows"]
    regional = load(REGIONAL)
    if regional["month"] != "2026-11":
        raise ValueError("Unmatched vintage")
    regions = regional["rows"]

    def raw(domain):
        return features(index[domain], regions.get(domain, [0] * 12))

    sets = cohorts(index)
    sites = sets["fr"]
    x = np.stack([raw(s.domain) for s in sites])
    y = np.log([s.pv for s in sites])
    model, prior = fit(x, y, SEED)
    matrix, limit = leverage(model)
    write_json(
        PUBLIC / "monthly-model.json",
        dict(
            **model.export(sites),
            columns=[2, 6, 7, 8, *EXTRA],
            weights=W.tolist(),
            precision=matrix.tolist(),
            limit=limit,
            digest=sha256(REGIONAL.read_bytes()).hexdigest(),
            k=K,
        ),
    )
    checks, trials, parity = {}, {}, {}

    def collect(key, subset, truth, trial):
        checks[key] = report(truth, trial)
        rows = records([s.domain for s in subset], truth, trial[:, 5], trial[:, :5])
        for r, flag, site in zip(rows, trial[:, 6], subset, strict=True):
            r.update(updated=bool(flag), source=site.source)
        trials[key] = rows

    paired = compare(x, y, SEED)
    previous = load(STUDIES / "regional-results.json")["trials"]
    for site, row, check in zip(sites, paired, previous["fr"], strict=True):
        if (site.domain, site.pv, row[4]) != (check["domain"], check["actual"], check["fold"]):
            raise ValueError("Different target or split")
        if not np.isclose(np.exp(row[5]), check["estimate"], rtol=1e-10):
            raise ValueError("Baseline changed")
    collect("month", sites, y, paired)
    professional = np.array([s.group == "pro" for s in sites])
    collect(
        "month_pro",
        [s for s in sites if s.group == "pro"],
        y[professional],
        apply(*fit(x[~professional], y[~professional], SEED), x[professional], 0),
    )
    # Independent stress test only. Do not mix DAP rolling totals into training.
    other = sets["us"]
    collect(
        "month_transfer",
        other,
        np.log([s.pv for s in other]),
        apply(model, prior, np.stack([raw(s.domain) for s in other]), 0),
    )
    for domain in ("v2ex.com", "36kr.com", "douban.com", "pku.edu.cn", "seu.edu.cn", "jd.com"):
        q = raw(domain)[None, :]
        result = apply(model, prior, q, 0)[0]
        order = model.full.predict(q)[1][0]
        parity[domain] = dict(
            updated=bool(result[6]),
            values=np.exp(result[:3]).tolist(),
            peers=[sites[i].domain for i in order[:3]],
        )
    write_json(ROOT / "live/test/fixtures/monthly.json", parity)
    write_json(PUBLIC / "monthly-summary.json", checks)
    write_json(
        STUDIES / "monthly-results.json",
        dict(
            checks=checks,
            trials=trials,
            stability={str(s): report(y, compare(x, y, s)) for s in (7, 17, 2024, 2026)},
        ),
    )
    for key, value in checks.items():
        print(key, value)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run()
