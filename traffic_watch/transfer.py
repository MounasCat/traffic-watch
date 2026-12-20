"""How useful are the first one, two and three local annual PV disclosures?"""

from collections import Counter, defaultdict
from hashlib import sha256
from math import exp, log
from statistics import median

import numpy as np

from .adaptive import stack
from .cn_common import root
from .cn_transfer import regional_uncertainty, summarize
from .domestic import features, fit, supported
from .io import write_json
from .peer_calibration import neighborhood, unique_peers
from .precision_cases import portals
from .signal_sources import PUBLIC, STUDIES, load
from .signal_study import regions

BUDGETS = (1, 2, 3)


def order(key):
    return sha256(key.encode()).digest()


def split(rows):
    """Leave one or more targets per group. Never rank references by outcome."""
    groups = defaultdict(set)
    for row in rows:
        if code := neighborhood(row):
            groups[code].add(root(row))
    references = set()
    for group in groups.values():
        references.update(sorted(group, key=order)[: min(3, len(group) - 1)])
    bank = [r for r in rows if root(r) in references]
    for row in rows:
        if not row["eligible"] or root(row) in references:
            continue
        peers = sorted(unique_peers(row, bank), key=lambda r: order(root(r)))
        if peers:
            yield row, peers


def held_out(train, test):
    """Refit the base inside every split, including all reference predictions."""
    pred = fit(train).predict([features(row) for row in test])
    return [
        dict(row, base=round(exp(value)), eligible=supported(train, row))
        for row, value in zip(test, pred, strict=True)
    ]


def inputs(row, peers):
    base = log(row["base"])
    center = median(log(p["pv"]) for p in peers)
    bias = median(log(p["pv"] / p["base"]) for p in peers)
    return np.array([base, center, base + bias * len(peers) / (len(peers) + 2)])


def learn(train):
    """Outer targets, their entire province and parents are absent from this function."""
    cases = []
    for tr, te in regions(train):
        cases.extend(split(held_out([train[i] for i in tr], [train[i] for i in te])))
    models = {}
    for size in BUDGETS:
        subset = [(r, ps[:size]) for r, ps in cases if len(ps) >= size]
        x = np.array([inputs(r, ps) for r, ps in subset])
        y = np.log([r["pv"] for r, _ in subset])
        models[size] = (stack(x, y), len(subset))
    return models


def predict(rows):
    records = []
    fits = {}
    for tr, te in regions(rows):
        train, test = [rows[i] for i in tr], [rows[i] for i in te]
        targets = list(split(held_out(train, test)))
        if not targets:
            continue
        models = learn(train)
        fits[test[0]["site"][:2]] = [
            dict(n=n, weights=weights.round(6).tolist()) for weights, n in models.values()
        ]
        for row, peers in targets:
            item = dict(
                series_id=row["series_id"],
                site=row["site"],
                pv=row["pv"],
                base=row["base"],
                peers=[p["series_id"] for p in peers],
            )
            for size in BUDGETS[: len(peers)]:
                x = inputs(row, peers[:size])
                item[f"local{size}"] = round(exp(x[1]))
                item[f"transfer{size}"] = round(exp(x @ models[size][0]))
                if size == 3:
                    item["blend"] = round(exp((x[1] + x[2]) / 2))
            records.append(item)
    return records, fits


def build():
    rows = portals(load(STUDIES / "precision-inputs.json")).rows
    records, fits = predict(rows)
    fixed = [r for r in records if len(r["peers"]) == 3]
    # The original three-reference cohort must be reproduced before comparing budgets.
    previous = load(STUDIES / "precision-results.json")["fixed"]["rows"]

    def signature(items):
        return {r["series_id"]: (r["base"], r["pv"], r["blend"], sorted(r["peers"])) for r in items}

    if signature(fixed) != signature(previous):
        raise ValueError("The locked reference experiment changed")
    names = ["base", "local1", "local2", "local3", "blend", "transfer1", "transfer2", "transfer3"]
    provinces = Counter(r["site"][:2] for r in fixed)
    largest = provinces.most_common(1)[0][0]
    sparse = {}
    for size in [1, 2]:
        group = [r for r in records if len(r["peers"]) == size]
        sparse[size] = summarize(group, ["base", f"local{size}", f"transfer{size}"])
    used = {host for r in records for host in [r["series_id"], *r["peers"]]}
    sites = {
        r["series_id"]: dict(name=r["name"], url=r["url"], pv=r["pv"])
        for r in rows
        if r["series_id"] in used
    }
    return dict(
        year=2025,
        methods=summarize(fixed, names),
        paired=regional_uncertainty(fixed, names),
        vsBlend=regional_uncertainty(fixed, ["blend", "transfer3"]),
        groups=len({neighborhood(r) for r in fixed}),
        provinces=provinces,
        largest=largest,
        withoutLargest=summarize([r for r in fixed if r["site"][:2] != largest], names),
        sparse=sparse,
        fits=fits,
        sites=sites,
        rows=records,
    )


def main():
    data = build()
    write_json(PUBLIC / "transfer.json", data)
    for key in ["methods", "paired", "vsBlend", "withoutLargest", "sparse"]:
        print(key, data[key])


if __name__ == "__main__":
    main()
