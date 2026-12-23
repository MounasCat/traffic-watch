"""Stress-test a public month using only its four most recent complete weeks.

This is a conditional comparison of possible trajectories. A future count need
not fall between them. Do not present these values as a prediction interval.
"""

from fractions import Fraction

WEIGHTS = (1, 1, 2, 4)


def scenarios(days, target_days):
    """Repeat each seven-day pattern starting on the target month's first weekday."""
    if type(target_days) is not int or not 28 <= target_days <= 31:
        raise ValueError("Expected the length of a calendar month")
    if not 28 <= len(days) <= 31 or any(type(v) is not int or v <= 0 for v in days):
        raise ValueError("Expected one complete, strictly positive prior calendar")
    # The day exactly 28 days before the next month is the same weekday as day 1.
    # Ignore the first one to three days of longer months, just as in V30.
    recent = days[-28:]
    return [sum(recent[start + i % 7] for i in range(target_days)) for start in range(0, 28, 7)]


def closest_point(point, low, high):
    """Nearest whole PV strictly within 9/5 of both extremes, if one exists."""
    if any(type(v) is not int or v < 1 for v in (point, low, high)) or low > high:
        raise ValueError("Expected positive, ordered scenario bounds")
    # To cover the entire range we need 5*high < 9*p and 5*p < 9*low.
    # Integer division handles a ratio exactly equal to 1.8 without a tolerance.
    first = 5 * high // 9 + 1
    last = (9 * low - 1) // 5
    if first > last:
        return None
    return min(last, max(first, point))


def compare(days, target_days):
    """Return the original weekday forecast and a separate sensitivity check."""
    weeks = scenarios(days, target_days)
    weighted = sum(w * x for w, x in zip(WEIGHTS, weeks, strict=True))
    point = round(Fraction(weighted, sum(WEIGHTS)))
    candidate = closest_point(point, min(weeks), max(weeks))
    return point, {
        "weeklyScenarios": weeks,
        "compatibleEstimate": candidate,
        "caution": "prior-weeks-only",
    }
