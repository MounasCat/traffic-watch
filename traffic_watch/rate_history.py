"""Monthly-only comparisons for public properties, without cross-project fitting."""

from calendar import monthrange
from datetime import date, timedelta
from math import sqrt
from statistics import median


def forecast(history: dict[str, int], target: str) -> dict | None:
    """Only read the preceding three calendar months. Never cross a gap."""
    start = date.fromisoformat(target + "-01")
    cursor = start
    rates = []
    for _ in range(3):
        end = cursor - timedelta(days=1)
        key = end.strftime("%Y-%m")
        pv = history.get(key)
        if pv is None:
            return None
        if type(pv) is not int or pv < 0:
            raise ValueError("Expected a non-negative calendar PV")
        if pv == 0:
            return None
        rates.append(pv / end.day)
        cursor = end.replace(day=1)
    length = monthrange(start.year, start.month)[1]
    return {
        "previous": max(1, round(length * rates[0])),
        "blend": max(1, round(length * sqrt(rates[0] * median(rates)))),
    }
