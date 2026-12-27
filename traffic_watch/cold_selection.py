"""Stress the historical model-selection step by withholding entire sources.

We already knew these outcomes when we proposed the grid. Nesting the search
inside each outer comparison limits reuse during selection, but cannot undo
that earlier exposure. The selected formula is not used for new URL lookups.
"""

from dataclasses import replace
from itertools import product
from math import expm1, fsum, hypot, log, log1p

from . import cold_cadence, cold_reference, cold_replay, small_capacity
from .cn_verified import point_metrics
from .small_site import fit
from .small_snapshot import load_snapshot

DATES = ("sum", "average", "max", "norm", "root", "balance", "window", "weight", "bounded")
SIZES = ("original", "links", "add", "floor")
MODES = ("same", "split")
GRID = tuple(product(DATES, SIZES, MODES))


def transform(values, context, candidate):
    """Four size/link rules, nine date rules, one or two date dimensions."""
    name, size, mode = candidate
    x = values.copy()
    age = x[4]
    mass = log1p(context.recent_mass)
    if x[0] is not None:
        if size == "add":
            x[0] = log1p(expm1(x[0]) + round(expm1(x[2])))
        elif size == "floor":
            x[0] = max(x[0], x[2])
    x[3] = log1p(int(size != "original") + context.roots + context.paths / 2)
    value = {
        "sum": age + mass,
        "average": (age + mass) / 2,
        "max": max(age, mass),
        "norm": hypot(age, mass),
        "root": log1p(expm1(age) + expm1(mass)),
        "balance": age + mass / 2,
        "window": age + min(mass, log(2)),
        "weight": age + mass / (1 + age),
        "bounded": min(log1p(365 / 30), age + mass),
    }[name]
    if mode == "same":
        x[4] = value
    else:
        x.append(value - age)
    return x


def select(sources, designs, labels, outer):
    """Select by inner hits, then mean log error, then the published grid order."""
    eligible = {h for h in labels if sources[h] != outer}
    groups = sorted({sources[h] for h in eligible})
    if len(groups) < 2:
        raise ValueError("Need separate inner training and validation sources")

    def loss(candidate):
        training, tests = designs[candidate]
        misses = 0
        errors = []
        for group in groups:
            # Both the outer source and the inner validation source are absent.
            inner = [p for h, p in training.items() if h in eligible and sources[h] != group]
            model = fit(inner)
            for host in sorted(eligible):
                if sources[host] == group:
                    point = round(model.predict(tests[host]))
                    pv = labels[host]
                    misses += 5 * max(point, pv) >= 9 * min(point, pv)
                    errors.append(abs(log(point / pv)))
        return misses, fsum(errors) / len(errors)

    return min(GRID, key=loss)


def replay():
    # Only non-sparse comparables vary across the grid. The original sparse
    # estimator and eligibility rules apply unchanged on each outer fold.
    original = load_snapshot(cold_replay.RESULTS)["rows"]
    contexts = cold_cadence.contexts()
    peers = cold_reference.peers("unseen.example")
    inputs, sources = {}, {}
    for host, source, home, snapshot, *_ in cold_replay.previous_sites():
        sparse, x = small_capacity.features(home, snapshot)
        if sparse:
            continue
        sources[host] = source
        inputs[host] = x, cold_cadence.check(contexts[host], home)
        if cold_reference.peers(host).keys() != peers.keys() - {host}:
            raise ValueError("A related site entered the comparison")

    # The cold reference contains no transfer cases. Each label below comes
    # from the 31 development feeds. All transfer outcomes are withheld.
    training = {h: p for h, p in peers.items() if not p.landing}
    labels = {h: p.actual for h, p in training.items()}
    if set(labels) != {h for h in inputs if sources[h] != "transfer"}:
        raise ValueError("Unexpected training scope")
    designs = {}
    for candidate in GRID:
        pool = {
            h: replace(p, features=transform(p.features, inputs[h][1], candidate))
            for h, p in training.items()
        }
        tests = {h: transform(x, c, candidate) for h, (x, c) in inputs.items()}
        designs[candidate] = pool, tests

    choices = {}
    estimates = {}
    for outer in sorted(set(sources.values())):
        candidate = select(sources, designs, labels, outer)
        choices[outer] = candidate
        pool, tests = designs[candidate]
        model = fit([p for h, p in pool.items() if sources[h] != outer])
        for host, group in sources.items():
            if group == outer:
                estimates[host] = round(model.predict(tests[host]))

    rows = []
    for old in original["source"] + original["transfer"]:
        host = old["host"]
        point = old["estimate"]
        if host in estimates and point is not None:
            point = estimates[host]
        rows.append(dict(host=host, source=old["source"], actual=old["actual"], estimate=point))
    return choices, rows


if __name__ == "__main__":
    choices, rows = replay()
    for source, parameters in choices.items():
        print(source, parameters)
    print("All", point_metrics(rows, "estimate"))
    print("Transfer", point_metrics([r for r in rows if r["source"] == "transfer"], "estimate"))
