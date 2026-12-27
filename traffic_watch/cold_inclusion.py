"""How often might a working counter record at least one pageview every day?

Two hypothetical experiments assign a fixed number of independent pageviews
to 30 dates. One uses equal odds. The other uses shapes of already selected
historical calendars. Neither measures uptime or unobserved traffic.
"""

import json
from statistics import median

import numpy as np

from . import cold_calendar, week_replay

DAYS = cold_calendar.DAYS[cold_calendar.BASE]
LIMIT = 300
COUNTS = (30, 45, 60, 75, 90, 100, 111, 117, 120, 150, 180, 200, 250, LIMIT)


def uniform():
    """Count sequences of dates with exactly j occupied dates after n views."""
    ways = [1] + [0] * DAYS
    probabilities = [0.0]
    for n in range(1, LIMIT + 1):
        for j in range(min(n, DAYS), 0, -1):
            # Reuse an occupied date, or reach one new date from j - 1.
            ways[j] = j * ways[j] + (DAYS - j + 1) * ways[j - 1]
        ways[0] = 0
        probabilities.append(ways[DAYS] / DAYS**n)
    return probabilities


def _poisson(rate):
    values = np.empty(LIMIT + 1)
    values[0] = np.exp(-rate)
    for i in range(1, LIMIT + 1):
        values[i] = values[i - 1] * rate / i
    return values


def by_profile(daily):
    """P(all days positive | total = n) for each n from 0 to LIMIT.

    Conditioning independent Poisson draws on their sum assigns each view
    to date i with probability daily[i] / sum(daily). The shared rate cancels.
    A rate of 120 keeps the denominator representable through n = 300.
    """
    if len(daily) != DAYS or any(type(v) is not int or v <= 0 for v in daily):
        raise ValueError("Expected a verified positive November calendar")
    total = sum(daily)
    joint = np.array([1.0])
    for count in daily:
        one_day = _poisson(120.0 * count / total)
        one_day[0] = 0  # Exclude this day being empty. Keep its original mass for k > 0.
        joint = np.convolve(joint, one_day)[: LIMIT + 1]
    return joint / _poisson(120.0)


def sensitivity():
    """Keep all 45 sites and give each calendar one vote per scenario."""
    known = cold_calendar.frozen()
    archive = week_replay.published()
    profiles = []
    for host, ((_, filing, actual), _) in known.items():
        entry = archive[host]
        daily = entry["days"][cold_calendar.BASE]
        if entry["filing"] != filing or sum(daily) != actual:
            raise ValueError("Calendar does not match historical site")
        profiles.append(by_profile(daily))
    baseline = uniform()
    return {
        "month": cold_calendar.BASE,
        "profiles": len(profiles),
        "assumption": "Each pageview independently selects a calendar day",
        "rows": [
            {
                "pageviews": n,
                "uniformProbability": baseline[n],
                "medianProfileProbability": float(median(row[n] for row in profiles)),
            }
            for n in COUNTS
        ],
    }


if __name__ == "__main__":
    print(json.dumps(sensitivity(), allow_nan=False))
