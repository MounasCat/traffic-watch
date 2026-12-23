"""Optional prior-only estimate when a counter does not report a full month.

Use only a verified public counter and the same hostname, path coverage and
Shanghai time window as the strict report. Never use its target-month count.
"""

import re
from datetime import date
from math import ceil

from .previous_month import BEFORE, CURRENT, residuals

_LABEL = re.compile(r"2026-10-(\d{2})(?:[ T]00:00:00(?:\.0{1,6})?Z?)?")


def parse(stats, daily):
    """Return reported bins, preserving explicit zeroes and absent dates separately."""
    total = stats.get("pageviews")
    if isinstance(total, dict):
        total = total.get("value")
    if type(total) is not int or total <= 0:
        raise ValueError("Expected a positive counter total")
    days = {}
    for row in daily["pageviews"]:
        stamp = _LABEL.fullmatch(row["x"])
        if not stamp:
            raise ValueError("Outside the October date range")
        day = int(stamp[1])
        value = row["y"]
        if not 1 <= day <= 31 or day in days or type(value) is not int or value < 0:
            raise ValueError("Duplicate date or invalid daily value")
        days[day] = value
    if sum(days.values()) != total:
        raise ValueError("Prior aggregate differs from the available day sum")
    if len(days) == 31 and min(days.values()) > 0:
        raise ValueError("Use the complete month rule")
    return days


def project(days):
    """Normalize weekday weights over reported days only. No zero filling."""
    if not days or any(
        type(k) is not int or not 1 <= k <= 31 or type(v) is not int or v < 0
        for k, v in days.items()
    ):
        raise ValueError("Invalid October series")
    # Four whole weeks end on October 31. Days with an explicit count of
    # zero participate in the mean. An absent day supplies no weight at all.
    amounts = [0] * 7
    weights = [0] * 7
    observations = [0] * 7
    for day, pv in sorted(days.items()):
        if day < 4:
            continue
        index = date(2026, 10, day).weekday()
        weight = (1, 1, 2, 4)[(day - 4) // 7]
        weights[index] += weight
        amounts[index] += pv * weight
        observations[index] += 1
    if min(observations) < 2 or not any(day >= 25 and pv > 0 for day, pv in days.items()):
        raise ValueError("Expected two bins per weekday and activity in the final week")
    means = [a / w for a, w in zip(amounts, weights, strict=True)]
    return round(sum(means[date(2026, 11, day).weekday()] for day in range(1, 31)))


def forecast(host, stats, daily, source, *, errors=None):
    """Keep incomplete-month information out of the observation schema."""
    days = parse(stats, daily)
    point = project(days)
    if errors is None:
        errors = residuals()
    factors = sorted(
        v for h, v in errors.items() if h.removeprefix("www.") != host.removeprefix("www.")
    )
    # This is a warning band, not calibrated coverage. Use the worst earlier
    # site rather than the complete-history percentile, and allow for holes.
    support = sum(v > 0 for k, v in days.items() if k >= 4)
    if not point or len(factors) < 9 or support < 7:
        raise ValueError("Insufficient prior activity or reference domains")
    radius = factors[-1] * 28 / support
    return dict(
        host=host,
        source=source,
        month=CURRENT,
        priorMonth=BEFORE,
        model="partial-weekday",
        reportedDays=len(days),
        positiveDays=sum(v > 0 for v in days.values()),
        sites=len(factors),
        caution="incomplete-prior",
        estimate=point,
        low=max(1, int(point / radius)),
        high=ceil(point * radius),
    )
