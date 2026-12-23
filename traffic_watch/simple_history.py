"""Verify the publisher's Simple Analytics monthly chart against daily totals.

The archived counter can outlive the website. Keep the historical property
separate from the live URL test and from the primary exact-host evaluation.
"""

import argparse
import json
import re
from calendar import monthrange
from datetime import date, datetime, timedelta
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlencode

from .cn_months import TZ
from .cn_verified import point_metrics
from .io import json_bytes, write_json
from .recorded_prior import typical_week
from .signal_sources import STUDIES, load

ROOT = STUDIES / "v36-check"
SOURCE = ROOT / "giwifi.json"
RESULTS = ROOT / "giwifi-results.json"
DIGEST = "84d1217ac866626e606f3c498069fffbf8d023eef1f0d58a8328817a2382b3e8"
HOST = "giwifi.iluoli.ren"
RANGES = (
    ("day", "2021-10-01", "2024-01-01"),
    ("day", "2024-01-01", "2026-01-01"),
    ("day", "2026-01-01", "2026-12-01"),
    ("month", "2021-10-01", "2026-12-01"),
)


def endpoint(unit, start, end):
    """Public chart only. No paths, visitors, IDs or user-level filters."""
    params = {
        "version": 6,
        "fields": "pageviews,histogram",
        "interval": unit,
        "start": start,
        "end": end,
        "timezone": TZ.key,
        "info": "false",
        "limit": 1000,
    }
    return f"https://dashboard.simpleanalytics.com/{HOST}.json?" + urlencode(params)


def bucket_series(receipt, unit, start, end, *, cache=None):
    """Validate the response's actual bounds as well as the request parameters."""
    first = datetime.fromisoformat(start).replace(tzinfo=TZ)
    stop = datetime.fromisoformat(end).replace(tzinfo=TZ)
    digest = receipt["sha256"]
    if (
        receipt["url"] != endpoint(unit, start, end)
        or not re.fullmatch("[a-f0-9]{64}", digest)
        or datetime.fromisoformat(receipt["start"]) != first
        or datetime.fromisoformat(receipt["end"]) + timedelta(milliseconds=1) != stop
        or type(receipt["pageviews"]) is not int
    ):
        raise ValueError("Unexpected chart, filters, date boundaries or metric")
    counts = dict(receipt["buckets"])
    if cache is not None:
        body = (cache / digest).read_bytes()
        if sha256(body).hexdigest() != digest:
            raise ValueError("Changed source")
        data = json.loads(body)
        if (
            data["ok"] is not True
            or data["hostname"] != HOST
            or data["timezone"] != TZ.key
            or any(data[k] != receipt[k] for k in ("pageviews", "start", "end"))
            or type(data["pageviews"]) is not int
            or any(type(x["pageviews"]) is not int for x in data["histogram"])
            or [(x["date"], x["pageviews"]) for x in data["histogram"]] != list(counts.items())
        ):
            raise ValueError("Chart disagrees with the preserved series")
    if any(type(v) is not int or v < 0 for v in counts.values()):
        raise ValueError("Counts must be nonnegative integers")
    # The provider may append an empty bucket at the exclusive upper bound.
    if end in counts and counts.pop(end) != 0:
        raise ValueError("A positive bucket extends beyond the calendar")
    current = first.date()
    for label in counts:
        if label != current.isoformat() or current >= stop.date():
            raise ValueError("Unexpected, reordered or missing date")
        step = 1 if unit == "day" else monthrange(current.year, current.month)[1]
        current += timedelta(days=step)
    if current != stop.date() or sum(counts.values()) != receipt["pageviews"]:
        raise ValueError("Chart length or sum does not reconcile")
    return counts


def months(data, *, cache=None):
    owner = load(ROOT / "owner-leads.json")["sites"][HOST]
    if (
        data["host"] != HOST
        or data["owner"] != owner["origin"]
        or data["dashboard"] != owner["report"]
        or data["timezone"] != TZ.key
    ):
        raise ValueError("Unexpected provider property")
    days = {}
    totals = {}
    for period, window in zip(data["periods"], RANGES, strict=True):
        series = bucket_series(period, *window, cache=cache)
        if window[0] == "day":
            if days.keys() & series.keys():
                raise ValueError("Overlapping windows")
            days.update(series)
        else:
            totals = series
    grouped = {}
    for label, total in totals.items():
        first = date.fromisoformat(label)
        length = monthrange(first.year, first.month)[1]
        values = [days.pop((first + timedelta(days=k)).isoformat()) for k in range(length)]
        if sum(values) != total:
            raise ValueError("Daily and monthly reports disagree")
        grouped[label[:7]] = values
    if days:
        raise ValueError("Daily counts outside monthly report")
    return grouped


def projections(prior, target_length):
    """A rolling check on an immediately preceding month with explicit daily bins.

    A chart zero is a zero *recorded count*. Service coverage is unknown.
    A wholly empty month breaks the series. Do not search back for a substitute.
    """
    if not prior or not any(prior):
        return {"rate": None, "weekday": None, "extended": None, "typicalWeek": None}
    rate = max(1, round(Fraction(sum(prior) * target_length, len(prior))))
    weekly = prior[-28:]
    active = [i for i, value in enumerate(prior) if value]
    weekday = extended = None
    if sum(v > 0 for v in weekly) >= 7 and any(weekly[-7:]):
        # The first day of the next month falls on the same weekday as
        # the first of the preceding 28 days, including leap years.
        weights = (1, 1, 2, 4)
        sums = [sum(weekly[j + 7 * i] * w for i, w in enumerate(weights)) for j in range(7)]
        weekday = round(Fraction(sum(sums[j % 7] for j in range(target_length)), 8)) or None
    if weekday is not None:
        extended = weekday
    elif (
        len(active) >= 3
        and active[0] < 7
        and active[-1] >= len(prior) - 7
        and active[-1] - active[0] >= 21
    ):
        extended = rate
    median = None
    if extended is not None:
        median = typical_week(dict(enumerate(prior, 1)), len(prior), target_length)
    return {
        "rate": rate,
        "weekday": weekday,
        "extended": extended,
        "typicalWeek": median if median is not None else extended,
    }


def study(*, cache=None):
    if sha256(SOURCE.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Changed historical input")
    series = months(load(SOURCE), cache=cache)
    previous = None
    rows, empty = [], []
    for month, values in series.items():
        points = projections(previous, len(values))
        previous = values
        if not any(values):
            empty.append(month)
            continue
        rows.append(
            {
                "month": month,
                "host": HOST,
                "actual": sum(values),
                "days": len(values),
                "positiveDays": sum(v > 0 for v in values),
                **points,
            }
        )
    positive = [r for r in rows if r["positiveDays"] == r["days"]]
    groups = {
        "recorded": rows,
        "positiveEveryDay": positive,
        "withZeroDays": [r for r in rows if r["positiveDays"] < r["days"]],
    }
    return {
        "archiveMonths": len(series),
        "recordedPV": sum(r["actual"] for r in rows),
        "emptyMonths": empty,
        "scores": {
            group: {
                field: point_metrics(sample, field)
                for field in ("rate", "weekday", "extended", "typicalWeek")
            }
            for group, sample in groups.items()
        },
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Optional raw responses named by SHA-256")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = study(cache=args.cache)
    if args.check:
        if json_bytes(report) != RESULTS.read_bytes():
            parser.error("Published Simple Analytics analysis differs from replay")
    else:
        write_json(RESULTS, report)
    print(report["scores"]["recorded"])
