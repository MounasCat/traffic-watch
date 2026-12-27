"""Revision of the V36 structural estimator after the first seven new labels.

This module fixes the calibration sample and exposes a domain-held-out replay.
No public monthly counter of the target is needed at prediction time.
"""

import argparse
from dataclasses import replace
from hashlib import sha256
from math import exp, log, log1p, sqrt
from statistics import median

from . import small_v36 as initial
from .io import json_bytes, write_json
from .signal_sources import STUDIES, load
from .small_site import MONTH, training, validate_home

RESULTS = STUDIES / "small-capacity.json"
NOVEMBER_SHA = "168e8462f617961f9b440d40a25ef087cd17faa7734f1a6f3604dbf064d54125"


def directory_feature(content: int, directories: int, links: int) -> float:
    """Estimate breadth when many documents share a few paths.

    Allow one homepage-sized listing for the root and one per directory.
    Only content beyond that allowance can lift the multi-directory proxy.
    Never infer more breadth than the number of linked internal paths.
    """
    if directories <= 1:
        breadth = sqrt(max(1, content - links))
    else:
        surplus = max(0, content - links * (1 + directories))
        breadth = max(directories, sqrt(surplus))
    return log1p(min(links, breadth))


def features(home, sitemap=None):
    group, x = initial.features(home, sitemap)
    if sitemap is not None:
        links = home["links"]
        x[1] = directory_feature(sitemap["content"], sitemap["directories"], links)
        if "topics" in sitemap:
            # Apply the same nonlinear transform to each interpretation
            # *before* averaging. Collapsing translations can flatten the map.
            alternate = directory_feature(sitemap["topics"], sitemap["parents"], links)
            x[1] = (x[1] + alternate) / 2
    return group, x


def fit_peers(homes, sites):
    """One vote per site, using its median complete month on the log scale."""
    pool = training(homes, sites, features=features)
    for host, peer in pool.items():
        values = [log(v["pageviews"]) for m, v in sites[host]["months"].items() if m <= MONTH]
        pool[host] = replace(peer, response=exp(median(values)))
    return pool


def panel():
    from .cn_followup import AUXILIARY, INPUT, forecasts

    homes, sites, old = initial.panel()
    fixed = forecasts()
    observed = load(INPUT)["sites"]
    additions = {}
    for host in sorted(fixed):
        row = fixed[host]
        if host in AUXILIARY or row["ranked"]:
            continue
        site = observed[host]
        home = row["home"]
        validate_home(home, site["source"][host][0]["sha256"], row["map"])
        if site.get("map") != row["map"] or host in sites:
            raise ValueError("Duplicate site or changed calibration features")
        # The first seven new labels were all observed for November. Do not
        # let later retrievals of prior months change the model after locking.
        target = site["months"][MONTH]
        additions[host] = target["pageviews"]
        homes[host] = home
        sites[host] = dict(site, months={MONTH: target})
    if sha256(json_bytes(additions)).hexdigest() != NOVEMBER_SHA:
        raise ValueError("Changed November calibration labels")
    pool = fit_peers(homes, sites)
    if len(pool) != 38 or pool.keys() - old.keys() != additions.keys():
        raise ValueError("Unexpected calibration panel")
    return homes, sites, pool


def estimator(pool, landing, *, exclude=""):
    return initial.estimator(pool, landing, exclude=exclude, rule=features)


def predict(host, home, snapshot, pool, *, models=None):
    return initial.predict(host, home, snapshot, pool, models=models, rule=features)


def replay():
    """Both rules see identical sites and months in every comparison."""
    from .cn_history import metrics

    homes, sites, pool = panel()
    control = training(homes, sites, features=initial.features)
    _, _, old = initial.panel()
    first = {h: peer for h, peer in pool.items() if h in old}
    november, earlier, transfer = [], [], []
    for host in sorted(homes):
        home, site = homes[host], sites[host]
        doc = site.get("map")
        updated = predict(host, home, doc, pool)
        original = initial.predict(host, home, doc, control)
        for month, obs in sorted(site["months"].items()):
            row = dict(
                host=host,
                month=month,
                filing=bool(site.get("filing")),
                actual=obs["pageviews"],
                revised=updated,
                initial=original,
            )
            (november if month == MONTH else earlier).append(row)
            if host not in old and month == MONTH:
                transfer.append(
                    dict(
                        row,
                        revised=predict(host, home, doc, first),
                        initial=initial.predict(host, home, doc, old),
                    )
                )

    def comparison(rows):
        return {
            model: metrics([dict(r[model], host=r["host"], actual=r["actual"]) for r in rows])
            for model in ("initial", "revised")
        }

    return dict(
        checks=dict(
            november=comparison(november),
            earlier=comparison(earlier),
            filing=comparison([r for r in november if r["filing"]]),
            reused=comparison(transfer),
        ),
        november=november,
        earlier=earlier,
        reused=transfer,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    results = replay()
    if args.check:
        if results != load(RESULTS):
            parser.error("Outdated structural comparison")
    else:
        write_json(RESULTS, results)
    print(results["checks"])
