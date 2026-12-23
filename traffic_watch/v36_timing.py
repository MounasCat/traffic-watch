"""A fixed summer transfer check on already identified counter properties.

The websites were screened in later months. This experiment only tests the
time rule. Its forecasts use preceding-month bins and calendar lengths only,
never target values or features extracted from later web pages.
"""

import argparse
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from .cn_external import read_source
from .cn_months import validate_sites
from .cn_verified import point_metrics, verify_script
from .io import json_bytes, write_json
from .public_month import discover
from .recorded_prior import typical_week
from .signal_sources import load
from .v36_validation import ROOT, calendar, load_lock, observation

COMPLETE = ROOT / "complete-counters.json"
JULY = ROOT / "july-lock.json"
AUGUST = ROOT / "reported-august.json"
SUMMARY = ROOT / "timing.json"
AUGUST_LOCK = ROOT / "august-lock.json"
SEPTEMBER = ROOT / "reported-september.json"
FOLLOW_UP = ROOT / "september.json"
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
    return {
        "julySHA256": sha256(JULY.read_bytes()).hexdigest(),
        **score(forecasts, july, august, 31),
    }


def september_lock():
    """Exclude all previous September screening decisions before reading target PV."""
    if (
        sha256(AUGUST_LOCK.read_bytes()).hexdigest()
        != "8373c68cae6cb6be862e0cda3f7664f3d8ae411fb2115e5f81aab6b5bd6e69c3"
    ):
        raise ValueError("Changed August lock")
    selected = load(AUGUST_LOCK)
    if (
        selected["prior"] != "2026-08"
        or selected["target"] != "2026-09"
        or selected["priorSHA256"] != sha256(AUGUST.read_bytes()).hexdigest()
    ):
        raise ValueError("Changed prior or target")
    august = load(AUGUST)
    hosts = sources()
    validate(august, "2026-08", hosts)
    eligible = {h: label for h, label in hosts.items() if h not in selected["alreadyScreened"]}
    forecasts = {
        h: {"automatic": info["automatic"], **predict(august["sites"][h], 30)}
        for h, info in eligible.items()
    }
    if len(forecasts) != 17 or forecasts != selected["forecasts"]:
        raise ValueError("August-only decisions changed")
    return eligible, forecasts


def september():
    eligible, forecasts = september_lock()
    if (
        sha256(SEPTEMBER.read_bytes()).hexdigest()
        != "af66937e72e32aad2f7f6a568360a28335e7f9cc8e325bdbbb41932ea4543448"
    ):
        raise ValueError("Changed September receipts")
    outcomes = load(SEPTEMBER)
    validate(outcomes, "2026-09", eligible)
    return {
        "augustLockSHA256": sha256(AUGUST_LOCK.read_bytes()).hexdigest(),
        **score(forecasts, load(AUGUST), outcomes, 30),
    }


def verified_months(cache=None):
    """Cross-check the two additional positive calendars against their study rows.

    With the original files available, verify the links, installation and
    measurement responses locally. Never follow a new URL in an offline test.
    """
    if (
        sha256(COMPLETE.read_bytes()).hexdigest()
        != "beb12aaec0fb497c7f4891362ce89f9cc326d22f5a64b0179bbe014819bcfd83"
    ):
        raise ValueError("Changed positive calendar manifest")
    sites = validate_sites(load(COMPLETE), cache)
    months = {
        "2026-08": load(AUGUST)["sites"],
        "2026-10": load_lock("gapped-priors")["sites"],
    }
    for host, site in sites.items():
        if list(site["source"]) != [host] or len(site["months"]) != 1:
            raise ValueError("Expected one unaliased month per new host")
        period, result = next(iter(site["months"].items()))
        extra = months[period][host]
        raw = result["hosts"][host]
        days = calendar(extra["total"], extra["reported"], 31)
        if (
            site["share"] != extra["source"]
            or result["pageviews"] != extra["total"]
            or raw["days"] != [days.get(i) for i in range(1, 32)]
            or any(raw[key]["sha256"] != extra["evidence"][key] for key in ("daily", "stats"))
        ):
            raise ValueError("Calendar, share or evidence mismatch")
        if cache is not None:
            verify_script(host, site, cache)
            docs = {r["url"]: read_source(r, cache) for r in site["source"][host]}
            home = docs[f"https://{host}/"]
            panel = discover(host, home, docs.__getitem__)
            if not panel or (panel[2], panel[3]) != (site["tracker"], site["share"]):
                raise ValueError("Unverified discovery path")
    return sites


def score(forecasts, prior, outcome, length):
    rows = [
        {
            "host": h,
            **forecasts[h],
            "priorStatus": observation(prior["sites"][h], length=31)["status"],
            **observation(outcome["sites"][h], length=length),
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
    return {**groups, "rows": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--cache", type=Path, help="Optional original HTML and counter responses by SHA-256"
    )
    args = parser.parse_args()
    verified_months(args.cache)
    for path, report in ((SUMMARY, study()), (FOLLOW_UP, september())):
        if args.check:
            if path.read_bytes() != json_bytes(report):
                parser.error(f"Published report differs from replay for {path.name}")
        else:
            write_json(path, report)
        print(path.name, report["all"])
