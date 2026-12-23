"""Replay adjacent, complete calendars. No URL discovery or network access here."""

import argparse
from datetime import timedelta
from hashlib import sha256

from . import (
    cn_extra_months,
    cn_followup,
    cn_second_lock,
    cuger_months,
    plausible_months,
    simple_history,
)
from .cn_months import TZ, period, verify_part
from .cn_verified import point_metrics
from .io import json_bytes, write_json
from .signal_sources import STUDIES, load
from .week_scenarios import compare

OUTPUT = STUDIES / "v36-check" / "week-results.json"
PANELS = (
    "cn-months",
    "cn-external",
    "cn-extra-months",
    "cn-verified",
    "cn-followup",
    "cn-transfer",
)
EARLIER = ("cn-history", "cn-backfill")
# SHA-256 of the eight binary SHA-256 digests in the order above.
PANEL_DIGEST = "318c6c5da4b3b9de446b0568c154aa7a4da1fb13934e3012a4c5ada8632f38e1"


def published():
    """Merge by exact tracker and hostname only. Reject an overlapping month."""
    paths = {k: STUDIES / f"{k}.json" for k in (*PANELS, *EARLIER)}
    signatures = b"".join(sha256(p.read_bytes()).digest() for p in paths.values())
    if sha256(signatures).hexdigest() != PANEL_DIGEST:
        raise ValueError("Published calendar inputs changed")
    panels = {k: load(p) for k, p in paths.items()}
    if any(panel["timezone"] != TZ.key for panel in panels.values()):
        raise ValueError("Inconsistent reporting calendar")
    # This file has split daily queries. Validate the segments before joining.
    cn_extra_months.validate(panels["cn-extra-months"])
    sources = {}
    for name in PANELS:
        for h, source in panels[name]["sites"].items():
            if list(source["source"]) != [h]:
                continue
            if name == "cn-verified" and h == "zhoukanglei.github.io":
                continue  # English-language control.
            if name in ("cn-followup", "cn-transfer") and (
                h in cn_followup.AUXILIARY or h in cn_second_lock.AUXILIARY
            ):
                continue  # Keep the same 16 V36 primary hosts.
            if h not in sources:
                sources[h] = {
                    "tracker": source["tracker"],
                    "share": source["share"],
                    "filing": bool(source.get("filing")),
                    "cohort": "v36" if name in ("cn-followup", "cn-transfer") else "earlier",
                    "days": {},
                }
            site = sources[h]
            if site["tracker"] != source["tracker"] or site["share"] != source["share"]:
                raise ValueError("Inconsistent public counter")
            for m, data in source["months"].items():
                if m in site["days"] or list(data["hosts"]) != [h]:
                    raise ValueError("Repeated or ambiguous host calendar")
                part = data["hosts"][h]
                if part["pageviews"] != data["pageviews"]:
                    raise ValueError("Monthly and host totals differ")
                if name != "cn-extra-months":
                    verify_part(source, h, m, part)
                site["days"][m] = part["days"]

    for name in EARLIER:
        for row in panels[name]["observations"]:
            h, m = row["host"], row["month"]
            site = sources[h]
            if m in site["days"]:
                raise ValueError("Backfill overlaps an existing month")
            verify_part(site, h, m, row)
            site["days"][m] = row["days"]
    if len({s["tracker"] for s in sources.values()}) != len(sources) or len(
        {h.removeprefix("www.") for h in sources}
    ) != len(sources):
        raise ValueError("Repeated counter or domain")
    return sources


def pairs(host, calendars):
    """Both months must be complete. Missing months never become adjacent."""
    for m, values in sorted(calendars.items()):
        start, n = period(m)
        if len(values) != n or any(type(x) is not int or x < 0 for x in values):
            raise ValueError("Invalid daily observations")
        before = (start - timedelta(days=1)).strftime("%Y-%m")
        previous = calendars.get(before)
        if not previous or min(previous) == 0 or min(values) == 0:
            continue
        point, stress = compare(previous, n)
        alternative = stress["compatibleEstimate"]
        yield {
            "host": host,
            "month": m,
            "prior": before,
            "priorPv": sum(previous),
            "weeklyScenarios": stress["weeklyScenarios"],
            "conflict": alternative is None,
            "weekday": point,
            "experiment": point if alternative is None else alternative,
            "actual": sum(values),
        }


def controls():
    """Separate properties with different publishers, coverage and calendars."""
    site = plausible_months.build()["sites"]["xuanwo.io"]
    yield "xuanwo.io", {m: r["daily"] for m, r in site["months"].items()}
    cuger = cuger_months.build()
    yield cuger["host"], {m: r["daily"] for m, r in cuger["months"].items()}
    if sha256(simple_history.SOURCE.read_bytes()).hexdigest() != simple_history.DIGEST:
        raise ValueError("GiWiFi history changed")
    yield simple_history.HOST, simple_history.months(load(simple_history.SOURCE))


def summarize(rows):
    def hit(r, key):
        return 5 * max(r[key], r["actual"]) < 9 * min(r[key], r["actual"])

    return {
        "weekday": point_metrics(rows, "weekday"),
        "experiment": point_metrics(rows, "experiment"),
        "conflicts": sum(r["conflict"] for r in rows),
        "changed": sum(r["weekday"] != r["experiment"] for r in rows),
        "gains": sum(not hit(r, "weekday") and hit(r, "experiment") for r in rows),
        "losses": sum(hit(r, "weekday") and not hit(r, "experiment") for r in rows),
    }


def study():
    rows = [
        dict(r, cohort=s["cohort"], filing=s["filing"])
        for h, s in sorted(published().items())
        for r in pairs(h, s["days"])
    ]
    groups = {
        "all": rows,
        "earlier": [r for r in rows if r["cohort"] == "earlier"],
        "v36": [r for r in rows if r["cohort"] == "v36"],
        "filing": [r for r in rows if r["filing"]],
        "under1000": [r for r in rows if r["priorPv"] < 1000],
        "conflict": [r for r in rows if r["conflict"]],
        "compatible": [r for r in rows if not r["conflict"]],
    }
    others = {h: list(pairs(h, values)) for h, values in controls()}
    extra = [row for group in others.values() for row in group]
    return {
        "umami": {k: summarize(group) for k, group in groups.items()},
        "controls": {k: summarize(group) for k, group in {"all": extra, **others}.items()},
        "pairs": rows,
        "controlPairs": extra,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = study()
    if args.check:
        if OUTPUT.read_bytes() != json_bytes(result):
            raise SystemExit("Calendar comparison differs from the saved evidence")
    else:
        write_json(OUTPUT, result)
    print(result["umami"]["all"], result["controls"]["all"])
