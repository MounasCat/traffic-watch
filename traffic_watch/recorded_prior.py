"""Diagnostics for sparse *recorded* pageviews, separate from full-site forecasts.

A calendar can have a reliable aggregate yet leave some dates unreported. We
cannot distinguish a quiet day from lost tracking. Preserve missing dates and
use the counter's own total only for a conditional recorded-volume comparison.
"""

from math import sqrt

from .partial_prior import parse


def scale(stats, daily):
    """Require activity at both ends of October and reconcile the entire month.

    A run of a few active dates, even one with a high total, could be a
    mid-month installation. Never silently extrapolate it to a whole month.
    """
    dates = parse(stats, daily)
    active = sorted(day for day, count in dates.items() if count > 0)
    if len(active) < 3 or active[0] > 7 or active[-1] < 25 or active[-1] - active[0] < 21:
        return None
    count = sum(dates.values())
    return {
        "priorRecordedPV": count,
        "reportedDays": len(dates),
        "positiveDays": len(active),
        "firstDay": active[0],
        "lastDay": active[-1],
        # Exact round-to-nearest arithmetic. The denominator is odd.
        "recordedProjection": max(1, (count * 30 + 15) // 31),
    }


def compare(structure, method, point, calendar):
    """Predeclared alternatives for the independent diagnostics only.

    Keep the release prediction when enough weekday history exists. An
    exploratory blend gives equal weight in log space to structure and
    partial weekday history when a week or more of dates is unreported.
    """
    released = point if point is not None else structure
    sparse = released
    if method == "insufficient" and calendar is not None:
        sparse = calendar["recordedProjection"]
    blend = sparse
    if (
        method == "partial-weekday"
        and point is not None
        and structure is not None
        and calendar is not None
        and calendar["reportedDays"] <= 24
    ):
        blend = round(sqrt(structure * point))
    return {
        "structure": structure,
        "released": released,
        "withSparsePrior": sparse,
        "withBlend": blend,
    }
