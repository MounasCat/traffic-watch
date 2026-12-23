"""Cross-check one Baidu Tongji site's historical PV and replay a much later URL lock.

This auxiliary series never enters model fitting or the main unfamiliar-site score.
No network calls. Raw charts and HTML are optional and stay outside the repository.
"""

import argparse
import json
from calendar import monthrange
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path

from . import pgsty_transfer as transfer
from .io import json_bytes, write_json
from .signal_sources import STUDIES, load
from .small_site import AS_OF

HOST = "blog.cuger.cn"
PANEL = f"https://{HOST}/statistics/"
METRIC = "pv_count"
LOCK = STUDIES / "small-lock-baidu-01.json"
RESULTS = STUDIES / "cuger-months.json"
COMMIT = "491798a383683c7375b912c31f715662ab02cbde"
LOCK_SHA = "ead49288687126d052067110698f8f093ed38b439c7ec1ec3c4dfe327ab38348"
# Digest of the seven monthly totals and the 214 corresponding daily counts.
MONTHS_SHA = "c84d46afc069245fc6fd688ac4fa9628c5cc17f60558c7a8bbfe369e14b24417"
CHARTS = {
    "trend": {
        "source": PANEL + "baidu_visitor_trend.json",
        "sha256": "0145bc6cab134d35afa316f1617c52e5f14a3ca1aa14a9c2ac44f42c4c785021",
        "code": {
            "url": PANEL + "index.js",
            "sha256": "fd5a3dc7ed973cc5ac8c60d1fa180174b48c2773e1c8ea9f59a3d3c9f90d4db9",
        },
    },
    "calendar": {
        "source": PANEL + "baidu_visitor_trend_daily.json",
        "sha256": "80b466f407789244d394d0e02b8f8336f70e3f1ae46a6773c1375a6b5a468715",
        "code": {
            "url": PANEL + "visit_calendar.js",
            "sha256": "967320488ff0533e23a87139bea050091c6e7b39a8049f1bbf0dc5c2e498f600",
        },
    },
}
# Local date/PV-only transcriptions retain the original labels and missing observations.
TRANSCRIPTS = {
    "trend": "e7899fcbe9ad5459e259c3fef3a30d0cd71f183a73c2d542f472480cca4af6a2",
    "calendar": "6625e60c2270acaf84eb9da19e0adb8bb8db15e13425adfb116e383d3fe08fc1",
}


def digest(data):
    normalized = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(normalized.encode()).hexdigest()


def unpack(body):
    """Read only date and PV cells from a publisher chart, without executing JavaScript."""
    result = json.loads(body)["result"]
    if result["fields"] != ["simple_date_title", METRIC]:
        raise ValueError("Unexpected Baidu chart dimensions or metric")
    labels, counts, *extra = result["items"]
    if any(extra) or any(not isinstance(x, list) or len(x) != 1 for x in labels + counts):
        raise ValueError("Expected one label and one PV value per observation")
    return [[day[0], pv[0]] for day, pv in zip(labels, counts, strict=True)]


def chart(cache, name):
    """Prefer the exact chart file. Permit the pinned date/PV transcription as a fallback."""
    source = CHARTS[name]
    path = cache / source["source"].rsplit("/", 1)[1]
    if path.is_file():
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != source["sha256"]:
            raise ValueError(f"Changed Baidu chart: {name}")
        return unpack(raw)
    transcript = load(cache / f"{name}.json")
    if digest(transcript) != TRANSCRIPTS[name] or transcript != {
        **source,
        "metric": METRIC,
        "dates": transcript["dates"],
    }:
        raise ValueError(f"Changed date/PV transcript: {name}")
    return transcript["dates"]


def _day(label):
    day = date.fromisoformat(label.replace("/", "-"))
    if day.strftime("%Y/%m/%d") != label:
        raise ValueError("Unexpected calendar label")
    return day


def reconcile(trend, calendar):
    """Match full monthly windows with every individual day. A dash means unavailable."""
    daily = {}
    for label, count in calendar:
        day = _day(label)
        if day in daily:
            raise ValueError("Duplicate date in daily chart")
        daily[day] = count
    months = {}
    seen = set()
    for label, count in trend:
        start, end = map(_day, label.split(" - "))
        key = start.isoformat()[:7]
        days = monthrange(start.year, start.month)[1]
        if key in seen or start > end or end.month != start.month or end.year != start.year:
            raise ValueError("Repeated or invalid month in trend chart")
        seen.add(key)
        if start.day != 1 or end.day != days or count == "--":
            continue
        values = [daily.get(start + timedelta(days=i)) for i in range(days)]
        if any(x is None or x == "--" for x in values):
            continue
        months[key] = {"actual": count, "daily": values}
    return months


def validate(months):
    """Check day coverage, arithmetic and snapshot identity even without local originals."""
    for key, item in months.items():
        first = date.fromisoformat(key + "-01")
        total, daily = item["actual"], item["daily"]
        if len(daily) != monthrange(first.year, first.month)[1]:
            raise ValueError(f"Incomplete calendar: {key}")
        if any(type(x) is not int or x < 0 for x in [total, *daily]):
            raise ValueError(f"Invalid pageview count: {key}")
        if sum(daily) != total:
            raise ValueError(f"Monthly and daily PV disagree: {key}")
    if digest(months) != MONTHS_SHA:
        raise ValueError("Changed set of complete months or daily observations")


def replay(cache=None):
    """Reuse the five structural models and the calendar-day rules of the GA4 replay."""
    raw = LOCK.read_bytes()
    if sha256(raw).hexdigest() != LOCK_SHA:
        raise ValueError("Changed Baidu forecast lock")
    frozen = json.loads(raw)
    sites = frozen["sites"]
    if frozen["asOf"] != AS_OF.isoformat() or set(sites) != {HOST}:
        raise ValueError("Unexpected feature cutoff or hostname")
    if cache is not None and (cache / "docs").is_dir():
        replayed = transfer._from_pages(sites, cache / "docs")
    else:
        replayed = transfer._from_features(sites)
    if replayed != sites:
        raise ValueError("Baidu structural predictions differ from the lock")
    return sites[HOST]


def observations(months, frozen):
    """Previous-month PV is a separate comparison. Never bridge an unobserved month."""
    rows = []
    for month, item in sorted(months.items()):
        days = len(item["daily"])
        first = date.fromisoformat(month + "-01")
        prior = months.get((first - timedelta(days=1)).isoformat()[:7])
        previous = round(prior["actual"] * days / len(prior["daily"])) if prior else None
        rows.append(
            dict(
                host=HOST,
                month=month,
                days=days,
                **item,
                **transfer.scaled(frozen, days),
                previous=previous,
            )
        )
    return rows


def scores(rows):
    counts = {}
    for field in (*transfer.DESIGNS, "previous"):
        result = transfer.metrics(rows, field)
        result["hitRate"] = round(result["hits"] / result["count"], 5) if result["count"] else None
        counts[field] = result
    return counts


def build(cache=None):
    frozen = replay(cache)
    if cache is None:
        months = {
            key: {"actual": row["actual"], "daily": row["daily"]}
            for key, row in load(RESULTS)["months"].items()
        }
    else:
        months = reconcile(chart(cache, "trend"), chart(cache, "calendar"))
    validate(months)
    rows = observations(months, frozen)
    paired = [row for row in rows if row["previous"] is not None]
    return dict(
        host=HOST,
        panel=PANEL,
        metric=METRIC,
        scope="Publisher's Baidu Tongji website property. Host filters undisclosed.",
        timezone=None,
        charts=CHARTS,
        commit=COMMIT,
        lockSha256=LOCK_SHA,
        asOf=AS_OF.isoformat(),
        referenceDays=transfer.REFERENCE_DAYS,
        months={
            r["month"]: {k: v for k, v in r.items() if k not in {"host", "month"}} for r in rows
        },
        checks=dict(all=scores(rows), paired=scores(paired)),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Local chart files and optional docs/ originals")
    parser.add_argument("--check", action="store_true", help="Check the published report offline")
    args = parser.parse_args()
    result = build(args.cache)
    if args.check:
        if RESULTS.read_bytes() != json_bytes(result):
            parser.error("Outdated Baidu monthly report")
    else:
        write_json(RESULTS, result)
    for field, row in result["checks"]["all"].items():
        print(field, f"{row['hits']}/{row['count']}", f"median {row['median']}x")


if __name__ == "__main__":
    main()
