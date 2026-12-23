"""Replay the two locked This Cute World studies, entirely offline.

The prior uses only captures published before November. The later snapshots
bracket a multi-host GA4 increment under explicit conditions. They never
supply point labels, live estimator features or parameters.
"""

import argparse
import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from itertools import pairwise
from pathlib import Path

from .waline_bounds import SHANGHAI, check, error_range, git_blob

STUDIES = Path(__file__).resolve().parents[1] / "data/studies"
FROZEN = {
    "thiscute-schedule": "40b29d90ddb79b0e165a569c7c6cafee38602aef9855f42e8c6408549cfe1ba4",
    "small-lock-cumulative-03": "df74ae25282059193140e9c672494fb53e68735bfaec3d5a2c1cedc7d2d316f9",
    "thiscute-prior": "300c08e0deba211c4ff1f49ae9b2fe94609cc2a502b7de491a3546a357158124",
    "thiscute-bounds": "fd77e0794be41711d09e3bde690757e766055554a2f27f21c1582e72c17cf3c8",
}
RAW = "https://raw.githubusercontent.com/ryan4yin/thiscute.world/"
LOCK = "https://github.com/MounasCat/traffic-watch/commit/"
START = datetime(2026, 11, 1, tzinfo=SHANGHAI)
END = datetime(2026, 12, 1, tzinfo=SHANGHAI)
MINUTE = timedelta(minutes=1)


def verified_bytes(path, digest):
    payload = path.read_bytes()
    check(sha256(payload).hexdigest() == digest, f"SHA-256 mismatch for {path.name}")
    return payload


def frozen(name):
    return json.loads(verified_bytes(STUDIES / f"{name}.json", FROZEN[name]))


def sources(evidence):
    """List immutable public URLs and the file names expected in a local cache."""
    script = evidence["collector"]
    yield script["sha256"], RAW + script["commit"] + "/update_statistics.py"
    for entry in evidence["auditArchive"]:
        yield entry["sha256"], RAW + entry["commit"] + "/data/website_statistics.json"


def published_at(record):
    return datetime.strptime(record["committedUTC"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def observations(records):
    """Accept the publisher's minute-resolution UTC+08 clock and integer totals."""
    result = []
    for record in records:
        at = datetime.strptime(record["capturedAt"], "%Y-%m-%dT%H:%MUTC%z")
        published = published_at(record)
        pv = record["cumulativePV"]
        check(at.tzinfo == SHANGHAI, "Unexpected publisher clock")
        check(at <= published < at + timedelta(hours=1), "Unexpected publication lag")
        check(type(pv) is int and pv > 0, "Invalid total.screenPageViews")
        if result:
            previous_time, previous_pv = result[-1]
            check(previous_time < at, "Out-of-order capture times")
            check(previous_pv <= pv, "Cumulative total decreased")
        result.append((at, pv))
    return result


def forecast(records):
    """Replay the locked forecast without accepting any observations from the target."""
    check(len(records) == 2, "Exactly two prior readings required")
    (first, before), (last, after) = observations(records)
    published = published_at(records[-1])
    check(last < START and published < START, "Reading unavailable before November")
    check(timedelta(days=14) <= last - first <= timedelta(days=60), "Invalid prior gap")
    check(after > before, "No positive change to normalize")
    minutes = (last - first) // MINUTE
    target = (END - START) // MINUTE
    # Exact half-up rounding. The period need not be an integer number of days.
    estimate = (2 * (after - before) * target + minutes) // (2 * minutes)
    return {
        "elapsedMinutes": minutes,
        "forecastMinutes": target,
        "differencePV": after - before,
        "normalizedForecastPV": estimate,
    }


def bounds(records):
    """Cross-subtract the nearest observed totals on either side of each boundary."""
    readings = observations(records)
    check(len(readings) == 5, "Expected two prior and three later readings")
    _, (a, before), (b, first), (c, last), (d, after) = readings
    check(a < START <= b < c < END <= d, "Missing November brackets")
    check(last > first, "Cannot evaluate factors with a nonpositive lower bound")
    return last - first, after - before


def select_snapshots(archive):
    """Apply the locked schedule to publication timestamps, independently of PV."""
    stamps = [published_at(x) for x in archive]
    check(all(a < b for a, b in pairwise(stamps)), "Unordered archive")
    before = [i for i, t in enumerate(stamps) if t < START]
    during = [i for i, t in enumerate(stamps) if START <= t < END]
    after = [i for i, t in enumerate(stamps) if END <= t]
    check(len(before) >= 2 and len(during) >= 2 and after, "Incomplete archive")
    anchor = stamps[before[-1]] - timedelta(days=30)
    older = min(before[:-1], key=lambda i: abs(stamps[i] - anchor))
    return [archive[i] for i in (older, before[-1], during[0], during[-1], after[0])]


def verify_cache(cache, evidence, locked):
    """Check all archived totals for declines. Never import the publisher's script."""
    script = evidence["collector"]
    source = verified_bytes(cache / script["sha256"], script["sha256"])
    check(git_blob(source) == script["blob"], "Changed collector")
    schedule = {x["commit"]: x for x in locked}
    records = []
    for entry in evidence["auditArchive"]:
        digest = entry["sha256"]
        raw = verified_bytes(cache / digest, digest)
        content = json.loads(raw)
        row = {
            "capturedAt": content["updateDate"],
            "cumulativePV": content["total"]["screenPageViews"],
            "committedUTC": entry["committedUTC"],
        }
        if entry["commit"] in schedule:
            expected = schedule[entry["commit"]]
            check(git_blob(raw) == expected["sourceBlob"], "Changed source blob")
            check(all(row[k] == expected[k] for k in row), "Published reading mismatch")
        records.append(row)
    values = observations(records)
    unchanged = sum(a[1] == b[1] for a, b in pairwise(values))
    summary = {"count": len(values), "unchanged": unchanged, "decreases": 0}
    check(summary == evidence["archiveSummary"], "Changed archive coverage")


def replay(cache=None):
    schedule = frozen("thiscute-schedule")
    structure = frozen("small-lock-cumulative-03")["sites"]["thiscute.world"]["v36"]
    prior = frozen("thiscute-prior")
    check(prior["scheduleSha256"] == FROZEN["thiscute-schedule"], "Mismatched forecast rule")
    prediction = forecast(prior["observations"])
    check(all(prior[k] == v for k, v in prediction.items()), "Changed forecast")

    evidence = frozen("thiscute-bounds")
    check(prior["structureFrozenAt"] == evidence["structureCommit"], "Changed structure lock")
    check(
        schedule["target"] == structure["month"] == prior["target"] == evidence["target"],
        "Changed month",
    )
    check(evidence["strictEligible"] is prior["strictEligible"] is False, "Unexpected eligibility")
    locked = prior["observations"] + evidence["afterLock"]
    selected = select_snapshots(evidence["auditArchive"])
    for row, pin, source in zip(locked, schedule["schedule"], selected, strict=True):
        check(all(row[k] == v for k, v in pin.items()), "Changed schedule")
        check(
            row["commit"] == source["commit"] and row["committedUTC"] == source["committedUTC"],
            "Archive does not match schedule",
        )
        check(row["sourceSha256"] == source["sha256"], "Changed raw file reference")
        check(row["collectorBlob"] == evidence["collector"]["blob"], "Changed collector")
    if cache is not None:
        verify_cache(cache, evidence, locked)
    lower, upper = bounds(locked)

    def factors(estimate):
        best, worst = error_range(estimate, lower, upper)
        return {"estimate": estimate, "bestFactor": round(best, 6), "worstFactor": round(worst, 6)}

    result = {
        "conditionalNovemberPV": {"lower": lower, "upper": upper},
        "structure": factors(structure["estimate"]),
        "prior": factors(prediction["normalizedForecastPV"]),
    }
    check(result == evidence["derived"], "Changed conditional result")
    return {
        "source": evidence["source"],
        "referenceHost": prior["referenceHost"],
        "target": prior["target"],
        "metric": evidence["metric"],
        "scope": evidence["scope"],
        "hostnameRoots": prior["hostnameRoots"],
        "captureTimezone": prior["captureTimezone"],
        "analyticsTimezone": prior["analyticsTimezone"],
        "strictEligible": False,
        "structureLock": LOCK + evidence["structureCommit"],
        "priorLock": LOCK + evidence["priorCommit"],
        "conditions": evidence["conditions"],
        "verifiedCaptures": len(locked) if cache is None else len(evidence["auditArchive"]),
        "archiveVerifiedFromCache": cache is not None,
        "priorCalculation": prediction,
        **result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--cache", type=Path, help="Verify the full raw archive by SHA-256")
    mode.add_argument("--urls", action="store_true", help="List cache file names and public URLs")
    args = parser.parse_args()
    if args.urls:
        for name, url in sources(frozen("thiscute-bounds")):
            print(name, url)
        return
    print(json.dumps(replay(args.cache), indent=2))


if __name__ == "__main__":
    main()
