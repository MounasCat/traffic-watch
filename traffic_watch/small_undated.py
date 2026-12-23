"""Optional comparison when the homepage has no usable timeline.

Use the same V36 peers and four observed features. Keep this comparison
separate from frozen estimates, observed PV and the default point forecast.
"""

from dataclasses import replace
from math import exp, log, log1p

from traffic_watch import small_capacity
from traffic_watch.small_site import fit


def _exposure(links, content):
    """Visible paths times the largest fraction of catalog items they could index."""
    return links * min(1, links / max(1, content))


def _weight(home, snapshot, reference):
    """An absent sitemap supplies no evidence for reclassification."""
    if not snapshot or not snapshot["content"]:
        return 0.0, "no-map"
    pages = snapshot["pages"]
    content = snapshot["content"]
    # Count sitemap paths excluded as listings, e.g. tags and archives.
    # Five per cent is a development heuristic, not a population threshold.
    if 20 * (pages - content) > pages:
        return 1.0, "listings"
    if len(reference) < 3:
        return 0.0, "few-peers"
    links = home["links"]
    excess = min(
        log1p(links) - log1p(max(n for n, _ in reference)),
        log1p(_exposure(links, content)) - log1p(max(q for _, q in reference)),
    )
    # A compact application or a deep archive can have one unusual dimension.
    # Require BOTH to exceed training support before blending the two estimates.
    weight = min(1.0, max(0.0, excess / log(1.8)))
    return weight, "dense-navigation" if weight else "sparse"


def predict(host, home, snapshot, homes, sites, pool):
    """Forecast from public structure only. The host is used solely for exclusion."""
    target = host.removeprefix("www.")
    peers = {h: p for h, p in pool.items() if h.removeprefix("www.") != target}
    if len({h.removeprefix("www.") for h in peers}) != len(peers):
        raise ValueError("Duplicate peers")
    sparse, x = small_capacity.features(home, snapshot)
    group = [p for p in peers.values() if p.landing == sparse]
    if len(group) < 4:
        raise ValueError("Need four comparable peers")
    baseline = fit(group).predict(x)
    weight, route = 0.0, "ordinary"
    if sparse:
        reference = []
        for other, p in peers.items():
            if not p.landing or not sites[other].get("map"):
                continue
            links = homes[other]["links"]
            content = sites[other]["map"]["content"]
            if content:
                reference.append((links, _exposure(links, content)))
        weight, route = _weight(home, snapshot, reference)
    adjusted = baseline
    if weight:
        # Drop recency rather than interpreting an invisible date as one year old.
        feeds = [replace(p, features=p.features[:4]) for p in peers.values() if not p.landing]
        alternative = fit(feeds).predict(x[:4])
        adjusted = exp((1 - weight) * log(baseline) + weight * log(alternative))
    return dict(
        baseline=round(baseline),
        estimate=round(adjusted),
        route=route,
        weight=round(weight, 6),
    )


def compare_navigation(host, home, snapshot, panel, primary):
    """Return additional context only when navigation changes an undated forecast."""
    if primary["group"] != "sparse" or not snapshot:
        return {}
    alt = predict(host, home, snapshot, *panel)
    if not alt["weight"] or alt["estimate"] == primary["estimate"]:
        return {}
    if alt["baseline"] != primary["estimate"]:
        raise ValueError("The diagnostic has a different baseline")
    # The timeline could be hidden by rendering. Show how wide outcomes
    # range across both types of peers. The primary bounds stay untouched.
    target = host.removeprefix("www.")
    peers = [p.actual for h, p in panel[2].items() if h.removeprefix("www.") != target]
    outcomes = [*peers, primary["low"], primary["high"], alt["estimate"]]
    return dict(
        sensitivity=dict(
            model="undated-navigation",
            estimate=alt["estimate"],
            reason=alt["route"],
            weight=alt["weight"],
            experimental=True,
        ),
        stress=dict(low=min(outcomes), high=max(outcomes)),
    )


def replay():
    """Keep simulated missing dates, genuine target months and controls apart."""
    from traffic_watch import cn_followup, cn_second_lock, fangtuo, pgsty_months
    from traffic_watch import pgsty_transfer as ga
    from traffic_watch.signal_sources import load
    from traffic_watch.small_site import MONTH

    panel = small_capacity.panel()
    homes, sites, pool = panel
    reference = {h.removeprefix("www.") for h in pool}
    development, masked = [], []
    for host in sorted(pool):
        home, snapshot = homes[host], sites[host].get("map")
        # Change only the site's published timeline for this intervention.
        hidden = dict(home, archive=False, daysSince=None, datedDays=0)
        for inputs, results in ((home, development), (hidden, masked)):
            forecast = predict(host, inputs, snapshot, *panel)
            results.append(dict(host=host, month=MONTH, **forecast, actual=pool[host].actual))

    def compare(host, site, actual, month=MONTH, days=30):
        if host.removeprefix("www.") in reference:
            raise ValueError("Calibration overlap")
        if site["capacity"] is None:
            out = dict(baseline=None, estimate=None, route="abstain", weight=0)
        else:
            out = predict(host, site["home"], site["map"], *panel)
            if out["baseline"] != site["capacity"]["estimate"]:
                raise ValueError("Baseline no longer matches the published lock")
            for key in ("baseline", "estimate"):
                out[key] = round(out[key] * days / 30)
        return dict(host=host, month=month, **out, actual=actual)

    # Freeze this sensitivity cohort even as other releases add new sites.
    batches = ("06", "08", "09", "10", "11", "12", "13", "15")
    locked = cn_followup.forecasts({k: cn_second_lock.LOCKS[k] for k in batches})
    counted = load(cn_second_lock.INPUT)["sites"]
    transfer = [
        compare(h, row, counted[h]["months"][MONTH]["pageviews"])
        for h, row in locked.items()
        if h not in cn_second_lock.AUXILIARY
    ]
    if len(transfer) != 9:
        raise ValueError("Unexpected transfer cohort")

    # The publisher operates a single ecosystem. Repeated months supply
    # sensitivity checks only. The same three abstentions must be retained.
    frozen = ga.replay()
    latest, repeated = [], []
    for entry in ga.observations(frozen, pgsty_months.load_months()):
        h = entry["host"]
        result = compare(h, frozen[h], entry["actual"], entry["month"], entry["days"])
        repeated.append(result)
        if entry["latest"]:
            latest.append(result)

    observed, _ = fangtuo.build()
    school = fangtuo.pinned(fangtuo.LOCK)["sites"][fangtuo.HOST]
    known = compare(fangtuo.HOST, school, observed["months"][MONTH])

    def summary(rows):
        return {k: ga.metrics(rows, k) for k in ("baseline", "estimate")}

    groups = dict(
        development=development, hidden=masked, primary=transfer, pgsty=latest, known=[known]
    )
    checks = {key: summary(rows) for key, rows in groups.items()}
    checks["pgstyAllMonths"] = summary(repeated)
    return dict(retrospective=True, checks=checks, groups=groups)


if __name__ == "__main__":
    import json

    print(json.dumps(replay(), ensure_ascii=False, indent=2))
