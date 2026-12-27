"""Display peer uncertainty without losing the most extreme held-out errors.

Keep the calibrated point from the second structural rule untouched. Offline
experiments and prediction locks retain the full envelope, including both tails.
"""

import argparse
from math import ceil

from . import small_capacity
from .io import write_json
from .signal_sources import STUDIES, load
from .small_site import MONTH

RESULTS = STUDIES / "small-bands.json"


def display(host, home, snapshot, pool, *, models=None):
    """A ranked reference range and the full stress range for supported feeds."""
    landing, values = small_capacity.features(home, snapshot)
    if models is None:
        model = small_capacity.estimator(pool, landing, exclude=host)
        models = {landing: model}
    else:
        model = models[landing]
    result = small_capacity.predict(host, home, snapshot, pool, models=models)
    return peer_range(result, model, values)


def peer_range(result, model, values):
    """Apply the same empirical interval rule to any fitted structural model."""
    if result["group"] != "feed" or result["caution"] or len(model.folds) < 20:
        return result
    # Each endpoint is the prediction from the other n-1 peers, expanded
    # by that fit's error on its omitted domain. Use the finite-sample lower
    # and upper order statistics at 0.10 and 0.90. These are not confidence
    # limits. The extreme outcomes remain available alongside the estimate.
    ends = [other.predict(values) for other, _ in model.folds]
    factors = [factor for _, factor in model.folds]
    lower = sorted(p / f for p, f in zip(ends, factors, strict=True))
    upper = sorted(p * f for p, f in zip(ends, factors, strict=True))
    k = (len(ends) + 1) // 10
    point = result["estimate"]
    result["stress"] = dict(low=result["low"], high=result["high"])
    result.update(low=max(1, min(point, int(lower[k - 1]))), high=max(point, ceil(upper[-k])))
    return result


def replay():
    """Assess intervals after model selection. Never replace an older locked interval."""
    from . import cn_followup, cn_second_lock

    fixed = cn_followup.forecasts(cn_second_lock.LOCKS)
    _, _, pool = small_capacity.panel()
    out = []
    for row in load(cn_second_lock.RESULTS)["rows"]:
        if row["month"] != MONTH or row["cohort"] != "primary" or not row["capacity"]:
            continue
        host = row["host"]
        site = fixed[host]
        r = display(host, site["home"], site["map"], pool)
        stress = r.get("stress", r)
        if r["estimate"] != row["capacity"] or (stress["low"], stress["high"]) != (
            row["capacityLow"],
            row["capacityHigh"],
        ):
            raise ValueError("Public estimate or outer bounds no longer match the lock")
        out.append(
            dict(
                host=host,
                actual=row["actual"],
                estimate=r["estimate"],
                low=r["low"],
                high=r["high"],
                stressLow=stress["low"],
                stressHigh=stress["high"],
                ranked="stress" in r,
            )
        )
    return {
        "cases": len(out),
        "ranked": sum(r["ranked"] for r in out),
        "inside": sum(r["low"] <= r["actual"] <= r["high"] for r in out),
        "insideStress": sum(r["stressLow"] <= r["actual"] <= r["stressHigh"] for r in out),
        "rows": out,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = replay()
    if args.check:
        if load(RESULTS) != report:
            parser.error("Outdated public interval evaluation")
    else:
        write_json(RESULTS, report)
    print({k: v for k, v in report.items() if k != "rows"})
