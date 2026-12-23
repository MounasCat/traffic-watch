"""One-month fallback for explicitly published, whole-month daily site counters."""

from math import ceil

from . import cn_history
from .cn_months import previous_case
from .io import write_json
from .signal_sources import PUBLIC, STUDIES, load
from .week_scenarios import compare

OUTPUT = PUBLIC / "prior-month.json"
CURRENT = "2026-11"
BEFORE = "2026-10"


def _october(days):
    if len(days) != 31:
        raise ValueError("Expected the complete October counter")
    return compare(days, 30)


def project(days):
    """Continue the V30 weekday rule from the 31 days of October into November."""
    return _october(days)[0]


def residuals():
    """A whole domain counts once, at its worst earlier one-step error."""
    sites = cn_history.registry()
    for h, extra in cn_history.validate(load(cn_history.INPUT), sites).items():
        sites[h]["months"].update(extra)
    factors = {}
    for h, site in sites.items():
        if list(site["source"]) != [h]:
            continue
        for month in site["months"]:
            if month >= CURRENT or not (trial := previous_case(h, site, month)):
                continue
            ratio = trial["actual"] / trial["estimate"]
            factors[h] = max(factors.get(h, 1), ratio, 1 / ratio)
    return factors


def forecast(host, days, source, *, errors=None, include_weeks=False):
    """Keep this product separate from measurements and cold-start estimates."""
    point, weeks = _october(days)
    if errors is None:
        errors = residuals()
    scores = sorted(
        e for h, e in errors.items() if h.removeprefix("www.") != host.removeprefix("www.")
    )
    rank = ceil(0.90 * (len(scores) + 1))
    if not 1 <= rank <= len(scores):
        raise ValueError("Insufficient independent counter history")
    radius = scores[rank - 1]
    result = dict(
        host=host,
        source=source,
        month=CURRENT,
        priorMonth=BEFORE,
        priorPv=sum(days),
        model="prior-weekday",
        estimate=point,
        sites=len(scores),
        low=max(1, int(point / radius)),
        high=ceil(point * radius),
    )
    # The public snapshot has its own fixed schema. Only the live URL client
    # requests the scenario comparison, which never affects the point or band.
    if include_weeks:
        result["weekCheck"] = weeks
    return result


def build():
    sites = cn_history.registry()
    sites.update(load(STUDIES / "cn-verified.json")["sites"])
    sites.update(load(STUDIES / "cn-transfer.json")["sites"])
    errors = residuals()
    reports = {}
    for h, s in sorted(sites.items()):
        if list(s["source"]) != [h] or CURRENT in s["months"] or BEFORE not in s["months"]:
            continue
        days = s["months"][BEFORE]["hosts"][h]["days"]
        reports[h] = forecast(h, days, s["share"], errors=errors)
    return reports


if __name__ == "__main__":
    write_json(OUTPUT, build())
