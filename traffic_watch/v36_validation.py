"""Offline audit of the V36 follow-up. No unobserved date becomes a zero."""

from __future__ import annotations

import argparse
import re
from collections import Counter
from hashlib import sha256
from urllib.parse import urlsplit

from . import small_current
from .cn_verified import point_metrics
from .io import json_bytes, write_json
from .recorded_prior import compare, scale, typical_week
from .signal_sources import STUDIES, load
from .small_automatic import project

ROOT = STUDIES / "v36-check"
RESULTS = ROOT / "summary.json"
# The four batches and two gapped files predate the corresponding November
# checks. The final two receipts document results, including later repairs.
PINS = {
    "reported-november": "ae8c42276538fb93933c41a5f74b4356e198043c8ef3323eefab5df8cd1260ec",
    "replay": "3f0e29314bfb70e20dd6c304a3806fb5b8f10b955ae83ac38ee44c5064fbdf29",
    "batch-01": "7707745b432d77c5a07b84ccb899c841f8f67bc5f51be76a53532686a889291b",
    "batch-02": "505545cdcbe0046732096e807d0cea0971d01e2ab784dc895d211deaa6265684",
    "batch-03": "edc3f803e03deafa3fbc0a59a78c0b3017a15274d8fe55638556f8466e5ad0e0",
    "batch-04": "1d8b9b55cac99443ab0e172d47a923c00fac534de68fbdc76c1bd3549db325b6",
    "gapped-lock": "f6295e88d447f7c9ed52ee293d6646afa436c84f2362c58e9c9c5cd5c7f4012c",
    "gapped-priors": "bb3f3ba7b58d9efe257c3af4cbce231227b361ceb2a815ae1c25c6e73116f9d7",
}
METHODS = (
    "structure",
    "released",
    "withSparsePrior",
    "withBlend",
    "displayLinks",
    "sitePoint",
    "replay",
    "weeklyOriginal",
    "weeklyReplay",
)


def calendar(total, reported, length):
    """Verify a dated aggregate, without filling holes or dropping explicit zeroes."""
    dates = {}
    if type(total) is not int or total < 0 or not isinstance(reported, dict):
        raise ValueError("Invalid monthly total or daily table")
    for label, value in reported.items():
        if not isinstance(label, str) or not re.fullmatch("[1-9][0-9]?", label):
            raise ValueError("Noncanonical day")
        day = int(label)
        if day > length or type(value) is not int or value < 0:
            raise ValueError("Out-of-range day or invalid count")
        dates[day] = value
    if sum(dates.values()) != total:
        raise ValueError("The monthly total disagrees with the daily series")
    return dates


def inputs(days):
    stats = {"pageviews": sum(days.values())}
    daily = {"pageviews": [{"x": f"2026-10-{i:02d}", "y": v} for i, v in days.items()]}
    return stats, daily


def forecasts(host, structure, lock):
    """Reproduce all locked comparisons using only the preceding month's report."""
    base = (structure["capacity"] or {}).get("estimate")
    method, point, alt = lock["prior"], None, None
    if method not in ("empty", "unavailable"):
        dates = calendar(lock["total"], lock["reported"], 31)
        stats, daily = inputs(dates)
        method, _, point = project(host, stats, daily)
        if method != "prior-weekday":
            alt = scale(stats, daily)
    if (method, point, alt) != (lock["prior"], lock["point"], lock["scale"]):
        raise ValueError("Changed October projection")
    manual = compare(base, method, point, alt)
    # An analyst's knowledge of a public panel is insufficient: the release
    # must have found the same panel from the URL without the outcome.
    original = manual if lock["eligiblePath"] else compare(base, "absent", None, None)
    if original != lock["automatic"] or manual != lock["manual"]:
        raise ValueError("Changed URL or assisted forecast")
    displayed = lock.get("extended", original)
    if displayed != (manual if "extended" in lock else original):
        raise ValueError("Display-only normalization changed the fitted value")
    return dict(**original, displayLinks=displayed["withSparsePrior"])


def observation(record, *, length=30):
    """Return status separately. In particular an empty report never scores."""
    if "reason" in record:
        if set(record) - {"reason", "batch"} or not record["reason"]:
            raise ValueError("Unavailable record cannot also be an observation")
        return {"status": record["reason"]}
    url = urlsplit(record["source"])
    region = record["region"]
    expected = {"/analytics/us", "/analytics/eu"} if url.hostname == "cloud.umami.is" else {""}
    evidence = record["evidence"]
    if (
        url.scheme != "https"
        or url.netloc != url.hostname
        or region not in expected
        or not re.fullmatch(
            r"(?:/analytics/(?:us|eu))?/share/[A-Za-z0-9_-]{8,64}(?:/[\w.-]+)?/?", url.path
        )
        or (url.path.startswith("/analytics/") and not url.path.startswith(region + "/share/"))
        or url.query
        or url.fragment
        or set(evidence) != {"stats", "daily"}
        or any(not re.fullmatch("[0-9a-f]{64}", digest) for digest in evidence.values())
    ):
        raise ValueError("Invalid public report or source digest")
    days = calendar(record["total"], record["reported"], length)
    if record["total"] == 0:
        return {"status": "empty", "observed": len(days)}
    active = sorted(d for d, v in days.items() if v)
    return {
        "status": "complete" if len(active) == length else "gapped",
        "observed": len(days),
        "active": len(active),
        "bothWeeks": active[0] <= 7 and active[-1] >= length - 6,
        "actual": record["total"],
    }


def load_lock(label):
    file = ROOT / (label + ".json")
    if sha256(file.read_bytes()).hexdigest() != PINS[label]:
        raise ValueError("Forecast or evidence lock changed")
    return load(file)


def summarize(rows):
    hits = [r for r in rows if "actual" in r]
    return {
        "attempts": len(rows),
        "status": dict(sorted(Counter(r["status"] for r in rows).items())),
        "recorded": len(hits),
        "scores": {name: point_metrics(hits, name) for name in METHODS},
    }


def weekly_alternative(record, eligible, baseline):
    """Post-outcome sensitivity check on already accepted October records only."""
    if not eligible or (not record["point"] and not record["scale"]):
        return baseline
    days = calendar(record["total"], record["reported"], 31)
    return typical_week(days, 31, 30) or baseline


def original_sites():
    """Verify that any gain on gapped reports transfers to the 16 complete outcomes."""
    sites = {row["host"]: site for row, site in small_current.primary()}
    samples = []
    for r in load(small_current.RESULTS)["rows"]:
        host = r["host"]
        alternative = r["estimate"]
        if r["method"] == "partial-weekday":
            _, values = small_current.october(host, sites[host])
            dates = {i: n for i, n in enumerate(values, 1) if n is not None}
            alternative = typical_week(dates, 31, 30) or alternative
        samples.append(
            {
                "host": host,
                "actual": r["actual"],
                "released": r["estimate"],
                "weekly": alternative,
            }
        )
    return {
        "baseline": point_metrics(samples, "released"),
        "alternative": point_metrics(samples, "weekly"),
        "rows": samples,
    }


def study():
    labels = load_lock("reported-november")
    if (labels["month"], labels["timezone"]) != ("2026-11", "Asia/Shanghai"):
        raise ValueError("Unexpected target period")
    sites = load_lock("gapped-lock")["sites"]
    prior = load_lock("gapped-priors")["sites"]
    replay = load_lock("replay")
    if len(sites) != 34 or set(sites) != set(prior) or set(sites) != set(labels["screened"]):
        raise ValueError("Missing or duplicate candidate")
    if not set(replay) <= set(sites):
        raise ValueError("Unexpected replay website")
    rows = []
    for host, structure in sites.items():
        ref = labels["screened"][host]
        initial = prior[host]
        prediction = forecasts(host, structure, initial)
        if "source" in ref and (
            ref["source"] != initial.get("source") or ref["region"] != initial.get("region")
        ):
            raise ValueError("Origin or region changed across months")
        # The replay reads actual V36 follow-up output from archived documents.
        # A new discovery may use the already fixed prior, never a refit.
        result = prediction["displayLinks"]
        site_point = prediction["released"]
        if host in replay:
            cli = replay[host]
            site_point = cli["estimate"]
            result = cli["projection"] if cli["projection"] is not None else cli["estimate"]
            if result != initial["manual"]["withSparsePrior"]:
                raise ValueError("Replay must select the frozen prior or structural fallback")
        rows.append(
            {
                "host": host,
                "group": structure["distribution"],
                "filing": structure["filing"],
                **prediction,
                "sitePoint": site_point,
                "replay": result,
                "weeklyOriginal": weekly_alternative(
                    initial, initial["eligiblePath"], prediction["withSparsePrior"]
                ),
                "weeklyReplay": weekly_alternative(initial, host in replay, result),
                **observation(ref),
            }
        )
    extra = {}
    for i in range(1, 5):
        batch = f"{i:02}"
        data = load_lock("batch-" + batch)
        for h, locked in data.get("sites", data.get("candidates")).items():
            record = labels["additional"][h]
            if record["batch"] != batch or h in extra or h in sites:
                raise ValueError("Duplicate or misplaced control")
            if "source" in record and "share" in locked and record["source"] != locked["share"]:
                raise ValueError("Counter changed")
            result = observation(record)
            if "actual" in result:
                dates = calendar(locked["aggregate"], locked["daily"], 31)
                stats, daily = inputs(dates)
                _, _, point = project(h, stats, daily)
                base = locked["structure"]["capacity"]["estimate"]
                output = compare(
                    base,
                    "insufficient" if point is None else "partial-weekday",
                    point,
                    scale(stats, daily),
                )
                if output["released"] != locked["forecast"]:
                    raise ValueError("Changed forecast for a new case")
                result.update(
                    structure=base,
                    released=output["released"],
                    withSparsePrior=output["withSparsePrior"],
                )
            extra[h] = result
    if len(extra) != 24 or set(extra) != set(labels["additional"]):
        raise ValueError("Missing control")
    primary = [r for r in rows if r["group"] == "primary"]
    return {
        "screened": summarize(rows),
        "weeklyOriginalSites": original_sites(),
        "primary": summarize(primary),
        "bothWeeks": summarize([r for r in primary if r.get("bothWeeks")]),
        "filing": summarize([r for r in primary if r["filing"]]),
        "additional": dict(sorted(Counter(r["status"] for r in extra.values()).items())),
        "controls": extra,
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = study()
    if args.check:
        if RESULTS.read_bytes() != json_bytes(report):
            parser.error("Published diagnostics differ from replay")
    else:
        write_json(RESULTS, report)
    print(report["primary"])
