"""Rebuild a domain-held-out experiment with frozen V33 source material."""

import argparse
from pathlib import Path

from . import cn_history
from .cn_external import read_source
from .cn_history import frozen_predictions, metrics
from .io import write_json
from .signal_sources import STUDIES, load
from .sitemap_month import fit_structure, read_maps
from .small_site import MONTH, Forecast, design, home_signals, training, validate_home

INPUT = STUDIES / "small-home.json"
RESULTS = STUDIES / "small-replay.json"


def calibration(cache: Path | None = None):
    """Use the V33 registry only, even after additional observations are published."""
    sites = cn_history.registry()
    for host, extra in cn_history.validate(load(cn_history.INPUT), sites).items():
        sites[host]["months"].update(extra)
    homes = load(INPUT)
    # hoa.moe already has an independent rank signal. The historical BNBU
    # handbook supplied no homepage that could be bound to the old counter.
    if set(homes) != sites.keys() - {"hoa.moe", "bnbutech.cn"}:
        raise ValueError("V33 calibration set changed")
    for host, home in homes.items():
        site = sites[host]
        ref = site["source"][host][0]
        snapshot = site.get("map")
        # Use the original homepage evidence throughout. One old map used a
        # second capture of the same page. Only retain its matching link count.
        validate_home(home, ref["sha256"], snapshot)
        if cache is None:
            continue
        if home_signals(read_source(ref, cache), host) != home:
            raise ValueError("Changed homepage signals")
        if snapshot:
            docs = snapshot["documents"]
            files = {ref["url"]: read_source(ref, cache) for ref in docs}
            rebuilt = read_maps(host, docs[0]["url"], files.__getitem__)
            if rebuilt != {k: v for k, v in snapshot.items() if k not in ("links", "homeSha256")}:
                raise ValueError("Changed sitemap signals")
    return homes, sites, training(homes, sites)


def predict(host, home, snapshot, pool):
    landing, _ = design(home, snapshot)
    return Forecast(pool, landing, exclude=host).predict(host, home, snapshot)


def refitted(host, sites, pool):
    """Same November calibration domains, with a map required by the older design."""
    rows = [
        (sites[h]["map"], p.actual)
        for h, p in pool.items()
        if h.removeprefix("www.") != host.removeprefix("www.") and "map" in sites[h]
    ]
    return round(fit_structure(rows, sites[host]["map"]))


def build(cache=None):
    homes, sites, pool = calibration(cache)
    earlier = frozen_predictions()
    nov, history = [], []
    for host, home in homes.items():
        site = sites[host]
        snapshot = site.get("map")
        forecast = predict(host, home, snapshot, pool)
        for month, obs in sorted(site["months"].items()):
            row = dict(
                forecast,
                host=host,
                month=month,
                actual=obs["pageviews"],
                filing=bool(site.get("filing")),
                hosts=list(site["source"]),
            )
            if month < MONTH:
                history.append(row)
                continue
            if month != MONTH:
                raise ValueError("Unexpected date in V33")
            if host in earlier:
                row["v33"] = earlier[host]
            if snapshot is not None:
                row["refit"] = refitted(host, sites, pool)
            nov.append(row)
    paired = [r for r in nov if "v33" in r]
    mapped = [r for r in nov if "refit" in r]
    if len(paired) != len(earlier):
        raise ValueError("Lost an older estimate")
    checks = dict(
        november=metrics(nov),
        feed=metrics([r for r in nov if r["group"] == "feed"]),
        sparse=metrics([r for r in nov if r["group"] == "sparse"]),
        filing=metrics([r for r in nov if r["filing"]]),
        singleHost=metrics([r for r in nov if len(r["hosts"]) == 1]),
        noMap=metrics([r for r in nov if r["pages"] is None]),
        oldPaired=metrics([r | r["v33"] for r in paired]),
        newPaired=metrics(paired),
        # The plain refit is a point-only ablation. It has no interval.
        oldRefit={
            k: v
            for k, v in metrics([dict(r, estimate=r["refit"]) for r in mapped]).items()
            if k != "inInterval"
        },
        newMapped=metrics(mapped),
        earlier=metrics(history),
    )
    return dict(reference=MONTH, checks=checks, november=nov, earlier=history)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache", type=Path, help="Optional directory of SHA-256-named public files"
    )
    args = parser.parse_args()
    report = build(args.cache)
    write_json(RESULTS, report)
    print(report["checks"])
