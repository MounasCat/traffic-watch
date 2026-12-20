"""Assess local annual disclosures separately from province-blind predictions."""

from collections import defaultdict
from hashlib import sha256
from math import exp, log
from statistics import median

from .cn_common import level, root
from .cn_transfer import regional_uncertainty, summarize
from .domestic import band, radius


def neighborhood(r):
    # Exclude province-administered counties that share a placeholder 90 code.
    code = r["site"][:4]
    return code if level(r["site"]) == 2 and not code.endswith("90") else None


def unique_peers(target, candidates):
    group = neighborhood(target)
    if not group:
        return []
    found = {}
    for row in sorted(candidates, key=lambda r: r["series_id"]):
        if (
            neighborhood(row) == group
            and root(row) != root(target)
            and row["site"] != target["site"]
        ):
            found.setdefault(root(row), row)
    return list(found.values())


def adjust(base, peers):
    if len(peers) < 3:
        raise ValueError("Three separate local references required")
    center = median(log(r["pv"]) for r in peers)
    shift = median(log(r["pv"] / r["base"]) for r in peers)
    correction = log(base) + shift * len(peers) / (len(peers) + 2)
    return dict(
        local=round(exp(center)),
        shift=round(exp(correction)),
        blend=round(exp((center + correction) / 2)),
    )


def fixed_references(rows):
    """One disjoint support set per city. Pick by host only, never by annual traffic."""
    groups = defaultdict(set)
    for r in rows:
        if key := neighborhood(r):
            groups[key].add(root(r))
    chosen = set()
    for roots in groups.values():
        if len(roots) >= 4:
            chosen.update(sorted(roots, key=lambda key: sha256(key.encode()).digest())[:3])
    return chosen


def trial(rows, *, strict):
    support = fixed_references(rows) if strict else set()
    bank = [r for r in rows if not strict or root(r) in support]
    records = []
    for r in rows:
        if not r["eligible"] or root(r) in support:
            continue
        peers = unique_peers(r, bank)
        if len(peers) < 3:
            continue
        records.append(
            dict(
                series_id=r["series_id"],
                site=r["site"],
                pv=r["pv"],
                base=r["base"],
                peers=[v["series_id"] for v in peers],
                **adjust(r["base"], peers),
            )
        )
    return records


def statistics(records):
    names = ["base", "local", "shift", "blend"]
    return dict(
        methods=summarize(records, names),
        paired=regional_uncertainty(records, names),
        vsLocal=regional_uncertainty(records, ["local", "blend"]),
        groups=len({r["site"][:4] for r in records}),
    )


def local_references(target, known, checks):
    peers = unique_peers(target, known)
    if len(peers) < 3:
        return None
    # No target-region observations in the interval quantile.
    residuals = [
        abs(log(r["pv"] / r["blend"])) for r in checks if r["site"][:2] != target["site"][:2]
    ]
    if len(residuals) < 20:
        return None
    point = adjust(target["base"], peers)["blend"]
    return dict(
        **band(point, radius(residuals)),
        n=len(residuals),
        peers=[dict(host=r["series_id"], source=r["url"]) for r in peers],
    )
