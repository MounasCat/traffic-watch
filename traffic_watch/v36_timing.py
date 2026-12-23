"""A fixed summer transfer check on already identified counter properties.

The websites were screened in later months. This experiment only tests the
time rule. Its forecasts use preceding-month bins and calendar lengths only,
never target values or features extracted from later web pages.
"""

import argparse
from fractions import Fraction
from hashlib import sha256

from .cn_verified import point_metrics
from .io import json_bytes, write_json
from .recorded_prior import typical_week
from .signal_sources import load
from .v36_validation import ROOT, calendar, load_lock, observation

JULY = ROOT / "july-lock.json"
AUGUST = ROOT / "reported-august.json"
SUMMARY = ROOT / "timing.json"
FIELDS = ("carry", "weekday", "extended", "typicalWeek")


def sources():
    """Use every matched Cloud host including those with no November counts."""
    receipt = load_lock("reported-november")
    eligible = load_lock("gapped-priors")["sites"]
    result = {}
    for group in ("screened", "additional"):
        for host, record in receipt[group].items():
            if not record.get("region"):
                continue
            observation(record)
            if not record["source"].startswith("https://cloud.umami.is/") or host in result:
                raise ValueError("Unexpected or duplicate counter")
            if group == "screened":
                original = eligible[host]["eligiblePath"]
            else:
                batch = load_lock("batch-" + record["batch"])
                # Batch 01 used a new loader that the release could not read.
                original = batch.get("sites", batch.get("candidates"))[host].get("original", False)
            result[host] = {
                "source": record["source"],
                "region": record["region"],
                "automatic": original,
            }
    if len(result) != 29:
        raise ValueError("Expected the 29 previously verified Cloud hosts")
    return dict(sorted(result.items()))


def weekday(days, length=31):
    """The 4th of a 31-day month is four weeks before the next 1st."""
    if sum(v > 0 for d, v in days.items() if d >= 4) < 7:
        return None
    if not any(v > 0 and d >= 25 for d, v in days.items()):
        return None
    averages = []
    for offset in range(7):
        entries = []
        for i, weight in enumerate((1, 1, 2, 4)):
            day = 4 + offset + 7 * i
            if day in days:
                entries.append((days[day], weight))
        if len(entries) < 2:
            return None
        numerator = sum(value * w for value, w in entries)
        averages.append(Fraction(numerator, sum(w for _, w in entries)))
    return round(sum(averages[i % 7] for i in range(length))) or None


def predict(record, length=31):
    """Scale the 31-day prior by the target length. Preserve abstentions."""
    if length not in (30, 31):
        raise ValueError("Unexpected period for the summer check")
    if "actual" not in observation(record, length=31):
        return dict.fromkeys(FIELDS)
    days = calendar(record["total"], record["reported"], 31)
    carry = max(1, round(Fraction(sum(days.values()) * length, 31)))
    active = sorted(day for day, value in days.items() if value)
    point = weekday(days, length)
    fallback = (
        len(active) >= 3 and active[0] <= 7 and active[-1] >= 25 and active[-1] - active[0] >= 21
    )
    extended = point if point is not None else (carry if fallback else None)
    weekly = typical_week(days, 31, length) if extended is not None else None
    return {
        "carry": carry,
        "weekday": point,
        "extended": extended,
        "typicalWeek": weekly if weekly is not None else extended,
    }


def validate(data, month, hosts):
    if data["month"] != month or data["timezone"] != "Asia/Shanghai":
        raise ValueError("Unregistered period or timezone")
    if set(hosts) != set(data["sites"]):
        raise ValueError("Missing or additional host")
    for h, row in data["sites"].items():
        observation(row, length=30 if month == "2026-09" else 31)
        if "reason" not in row and any(row[k] != hosts[h][k] for k in ("source", "region")):
            raise ValueError("Counter or region changed")


def lock(july):
    """Recreate the signed-off forecasts from just the first input file."""
    refs = sources()
    validate(july, "2026-07", refs)
    return {
        host: {"automatic": info["automatic"], **predict(july["sites"][host])}
        for host, info in refs.items()
    }


def summarize(rows):
    outcomes = [x for x in rows if "actual" in x]
    return {
        "hosts": len(rows),
        "recorded": len(outcomes),
        "scores": {k: point_metrics(outcomes, k) for k in FIELDS},
    }


def study():
    if (
        sha256(JULY.read_bytes()).hexdigest()
        != "21011c5e256344f1b29c1ff0911009f2ae3329316d139b06cbd46072128f60f0"
    ):
        raise ValueError("Changed July lock")
    if (
        sha256(AUGUST.read_bytes()).hexdigest()
        != "c62bddd4d67ed1a37d62daa693e7e2d268ff43203ffd6984fdba5f90e0f55957"
    ):
        raise ValueError("Changed August receipts")
    july = load(JULY)
    forecasts = lock(july)
    if forecasts != july["forecasts"]:
        raise ValueError("July-only decisions changed")
    august = load(AUGUST)
    validate(august, "2026-08", sources())
    rows = [
        {
            "host": h,
            **forecasts[h],
            "priorStatus": observation(july["sites"][h], length=31)["status"],
            **observation(august["sites"][h], length=31),
        }
        for h in forecasts
    ]
    groups = {}
    for name, group in (("all", rows), ("automatic", [r for r in rows if r["automatic"]])):
        groups[name] = {
            "combined": summarize(group),
            **{
                status: summarize([r for r in group if r["status"] == status])
                for status in ("complete", "gapped", "empty")
            },
        }
    return {"julySHA256": sha256(JULY.read_bytes()).hexdigest(), **groups, "rows": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = study()
    if args.check:
        if SUMMARY.read_bytes() != json_bytes(report):
            parser.error("Published earlier-month check differs from replay")
    else:
        write_json(SUMMARY, report)
    print(report["all"])
