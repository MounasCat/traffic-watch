"""Audit eight DNS lists as an alternative signal. No production dependency."""

from zipfile import ZipFile

import numpy as np
from sklearn.model_selection import KFold

from . import lean
from .lean import Feature, TrialColumn
from .reach import score
from .reach_sources import verified
from .regional_sources import DNS, DNS_SHA, dns_rows

DATES = {
    "2026-11-04": "75c336cd02dce6061a4e0ddaf065a5a22bc852498450288647c2a48728d6b20f",
    "2026-11-08": "12685cbf649c4fa35617f351038d4306dca5e586f74f2096d8e63d5307a8be4a",
    "2026-11-11": "ab7b302d79b02e42a649df83477c171e56ecbbef1f26ac1b013a45840731e4a6",
    "2026-11-15": DNS_SHA,
    "2026-11-18": "341096237451925aa004ae3a0e5242ecbf4b0e81199859b34ed8ebce00dbe6ab",
    "2026-11-22": "e6d614949efc42cf743828170f080314c18c4d5d52bd168e1ac9337906eab67e",
    "2026-11-25": "6c4a88e3d65e6f2a44754f0a7f103b0e7cb9e37eed288aeea69238b14961775e",
    "2026-11-29": "080472c4a7d74d65b563d2bcd6c83c5c32aa78997a5c93f6e8dbe0d1c65150ec",
}


def collect(sites, folder):
    """Each list supplies just the best rank of the root or www, if present."""
    ranks = {s.domain: [] for s in sites}
    for date, digest in DATES.items():
        url = DNS.replace("2026-11-15", date)
        path = verified(folder / f"dns-{date}.zip", url, digest)
        with ZipFile(path) as z, z.open("top-1m.csv") as stream:
            rows = dns_rows(stream, ranks)
        for host, series in ranks.items():
            series.append(rows.get(host, [0, 0])[1] or None)
    return ranks


def evaluate(sites, x, y, ranks):
    if set(ranks) != {s.domain for s in sites}:
        raise ValueError("DNS study and publisher cohort differ")
    values = []
    for site in sites:
        row = ranks[site.domain]
        if len(row) != len(DATES) or any(
            v is not None and (type(v) is not int or not 1 <= v <= 1_000_000) for v in row
        ):
            raise ValueError("Invalid DNS dates or rank")
        values.append([v or 2_000_000 for v in row])
    weights = np.log1p(1e6 / np.asarray(values))
    mid = list(DATES).index("2026-11-15")
    if not np.allclose(weights[:, mid], x[:, Feature.DNS_HOME_RANK]):
        raise ValueError("DNS baseline rank changed")
    smooth = x.copy()
    smooth[:, Feature.DNS_HOME_RANK] = weights.mean(axis=1)
    trials = {}
    for seed in (42, 7, 17, 2024, 2026):
        baseline = lean.compare(x, y, seed)
        points = baseline[:, TrialColumn.ESTIMATE].copy()
        # Change the regression signal only. Distances and fallback eligibility
        # remain frozen so a coverage change cannot masquerade as a better fit.
        for fold, (train, test) in enumerate(KFold(5, shuffle=True, random_state=seed).split(x), 1):
            ids = test[baseline[test, TrialColumn.UPDATED].astype(bool)]
            model = lean.Compact(smooth[train], y[train], seed + fold)
            points[ids] = model.predict(smooth[ids])[:, 0]
        errors = np.abs(points - y)
        trials[str(seed)] = dict(**score(errors), hits=int(sum(errors < np.log(1.8))))
    return dict(dates=list(DATES), ranks=ranks, scores=trials)
