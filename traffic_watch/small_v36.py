"""V36 features and domain-held-out replay for unranked public homepages.

The feature rule accepts no measured traffic. The separate, fixed V35 counter
panel supplies training responses. Every domain has the weight of one peer.
"""

import argparse
from hashlib import sha256
from math import expm1, log, log1p, sqrt

from .io import write_json
from .signal_sources import STUDIES, load
from .small_site import MONTH, Forecast, design, training, validate_home

RESULTS = STUDIES / "small-v36.json"


def features(home, sitemap=None):
    """Separate very short navigation from the undated tools in the old panel."""
    undated, values = design(home, sitemap)
    links = home["links"]
    # A single-page app with no visible navigation tells us almost nothing.
    # Never interpret zero HTML links there as the absence of an audience.
    shell = links == 0 and sitemap is not None and sitemap["pages"] == 1
    group = undated and (links >= 5 or shell)
    if sitemap is not None:
        size, depth = values[:2]
        if depth <= log1p(1):
            # Flat paths can hide an archive. Use a damped proxy for content
            # beyond the front page. Do not alter observed directory counts.
            depth = log1p(sqrt(max(1, expm1(size) - links)))
        # Folder depth cannot provide unlimited evidence of navigation.
        values[1] = min(depth, log1p(links))
    return group, values


def panel():
    """Fixed development set. Later observations cannot enter this pool."""
    from .cn_verified import INPUT, LOCK, LOCK_SHA, SUPPLEMENT
    from .small_replay import calibration as original

    homes, sites, old = original()
    if sha256(LOCK.read_bytes()).hexdigest() != LOCK_SHA:
        raise ValueError("Changed first-round feature manifest")
    locked = load(LOCK)["sites"]
    new = load(INPUT)["sites"]
    if locked.keys() != new.keys() or set(new) & sites.keys():
        raise ValueError("Unmatched V35 cohort")
    for host, row in new.items():
        if host in SUPPLEMENT and SUPPLEMENT[host] != "other-month":
            continue
        ref = row["source"][host][0]
        home = locked[host]["home"]
        validate_home(home, ref["sha256"], row.get("map"))
        homes[host] = home
        sites[host] = row
    pool = training(homes, sites, features=features)
    if len(pool) != 31 or len(pool.keys() - old.keys()) != 7:
        raise ValueError("Changed calibration pool")
    return homes, sites, pool


def estimator(pool, landing, *, exclude="", rule=features):
    return Forecast(pool, landing, exclude=exclude, features=rule)


def caution(pool, model, values, snapshot):
    """Flag unsupported inputs before median imputation or clipping, without using PV."""
    if not snapshot:
        return "no-map"
    rows = [p.features for host, p in pool.items() if host.removeprefix("www.") in model.hosts]
    for i, value in enumerate(values):
        column = [r[i] for r in rows if r[i] is not None]
        if value is None or len(column) < 3:
            continue
        if max(min(column) - value, value - max(column)) > log(1.8):
            return "extrapolation"
    return None


def predict(host, home, snapshot, pool, *, models=None, rule=features):
    """Reuse fitted models only for a disjoint external cohort."""
    landing, values = rule(home, snapshot)
    model = models[landing] if models else estimator(pool, landing, exclude=host, rule=rule)
    if model.features is not rule:
        raise ValueError("Prediction rule differs from the fitted design")
    result = model.predict(host, home, snapshot)
    result["caution"] = caution(pool, model, values, snapshot)
    if not landing and home["datedDays"] < 2 and not home["archive"]:
        result["group"] = "thin"
    return result


def summarize(rows):
    from .cn_history import metrics

    return dict(
        november=metrics(rows),
        singleHost=metrics([r for r in rows if len(r["hosts"]) == 1]),
        filing=metrics([r for r in rows if r["filing"]]),
        noMap=metrics([r for r in rows if r["pages"] is None]),
        flagged=metrics([r for r in rows if r["caution"]]),
        unflagged=metrics([r for r in rows if not r["caution"]]),
        withMap=metrics([r for r in rows if r["pages"] is not None]),
        **{k: metrics([r for r in rows if r["group"] == k]) for k in ("feed", "thin", "sparse")},
    )


def replay():
    from .cn_history import metrics
    from .small_replay import calibration as original

    homes, sites, pool = panel()
    old_homes, _, _ = original()
    legacy = training(old_homes, sites, features=features)
    combined_v34 = training(homes, sites)
    earlier, november, first, reference = [], [], [], []
    for host in sorted(homes):
        home, site = homes[host], sites[host]
        snapshot = site.get("map")
        row = predict(host, home, snapshot, pool)
        for month, obs in sorted(site["months"].items()):
            record = dict(
                row,
                host=host,
                month=month,
                actual=obs["pageviews"],
                filing=bool(site.get("filing")),
                hosts=list(site["source"]),
            )
            if month < MONTH:
                earlier.append(record)
                continue
            if month != MONTH:
                raise ValueError("Unexpected month")
            november.append(record)
            # Apply each feature rule to exactly the same training folds.
            group, _ = design(home, snapshot)
            prior = Forecast(combined_v34, group, exclude=host)
            ref = record | prior.predict(host, home, snapshot)
            del ref["caution"]
            reference.append(ref)
            if host not in old_homes:
                # The first seven informed feature selection, even though
                # their responses are excluded here. This is development data.
                first.append(record | predict(host, home, snapshot, legacy))
    checks = dict(
        **summarize(november),
        earlier=metrics(earlier),
        sameFoldV34=metrics(reference),
        firstReused=metrics(first),
    )
    return dict(
        reference=MONTH,
        checks=checks,
        november=november,
        earlier=earlier,
        sameFoldV34=reference,
        firstReused=first,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = replay()
    if args.check:
        if data != load(RESULTS):
            parser.error("Outdated V36 domain replay")
    else:
        write_json(RESULTS, data)
    print(data["checks"])
