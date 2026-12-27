"""Check one cross-sector case. Never build a commercial archive from the chart.

The notice dates the publication. The official chart supplies an approximate
monthly PV, in units of ten thousand. They are two parts of the same source.
"""

import argparse
import re
from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from statistics import median

from . import cold_cadence, cold_pairs, cold_reference
from .signal_sources import PUBLIC, STUDIES
from .small_snapshot import load_snapshot

LOCK = STUDIES / "cold-civic-01.json"
REVIEW = STUDIES / "cold-civic-review-01.json"
COMMIT = "a982b56414518ac3b1ac93fdd3e6032ea595f345"
COMMITTED = datetime(2026, 12, 27, 19, 51, 10, tzinfo=UTC)
AGENCY = re.compile(r"yjglj?\.[a-z0-9.-]+\.gov\.cn")
# Match fields as data. Do not execute the site's JavaScript or collect the
# adjacent visitor series, which has a different definition and unit.
PV = re.compile(
    r'year:\s*"(\d{4})",\s*month:\s*"([1-9]|1[0-2])月",\s*batch:\s*"",\s*'
    r'affiliation:\s*"网站浏览次数（万次）",\s*datavalue:\s*"(\d+(?:\.\d)?)"'
)


def peers(target):
    """All eligible 2025 agency reports from the same public tables as the site."""
    annual = {}

    def include(name, year, pv):
        if year != 2025 or not AGENCY.fullmatch(name):
            return
        if name in annual or name == target or type(pv) is not int or pv <= 0:
            raise ValueError("Related, repeated or invalid annual observation")
        annual[name] = pv

    for name, rows in load_snapshot(PUBLIC / "cn-portals.json").items():
        for year, pv, *_ in rows:
            include(name, year, pv)
    for group in ("supplement", "verification", "additional", "reviewed"):
        for row in load_snapshot(PUBLIC / f"cn-{group}.json"):
            include(row["host"], row["year"], row["pv"])
    return annual


def chart(raw):
    """Read an owner's local copy and return only the selected research month."""
    values = {}
    for year, month, displayed in PV.findall(raw.decode("utf-8")):
        key = f"{year}-{int(month):02}"
        if key in values:
            raise ValueError("Repeated portal calendar month")
        values[key] = displayed
    expected = {f"{n // 12}-{n % 12 + 1:02}" for n in range(2022 * 12 + 6, 2026 * 12 + 10)}
    if values.keys() != expected:
        raise ValueError("Review the new period or schema before using it")
    return values["2026-10"]


def evidence(lock, report):
    """Require one approximate publisher figure, never a verified host label."""
    host = lock["host"]
    month = lock["priority"]
    title, column = report["announcement"], report["chart"]
    if (
        report["lock"] != COMMIT
        or report["month"] != month
        or report["host"] != host
        or report["scope"] != "government-portal"
        or report["timeZone"] is not None
        or report["exactHost"] is not None
        or report["approximate"] is not True
        or report["metric"] != "网站浏览次数（万次）"
        or report["display"] != "13.1"
        or report["multiplier"] != 10_000
        or title["url"] != lock["publicPages"][month]
        or column["url"] != title["url"].split("content/")[0]
        or (column["first"], column["last"], column["months"]) != ("2022-07", "2026-10", 52)
    ):
        raise ValueError("Different source, scope, unit or time period")
    for item in (title, column):
        when = datetime.fromisoformat(item["readAt"])
        if (
            not when.tzinfo
            or when <= COMMITTED
            or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"])
        ):
            raise ValueError("Missing or premature evidence")
    return int(Decimal(report["display"]) * report["multiplier"])


def verify(cache=None):
    if sha256(LOCK.read_bytes()).hexdigest() != (
        "ade98d4de4569ca4cc9a7f3749b2ade7c2882105820094e13f5b4d4ad78bb0d1"
    ):
        raise ValueError("Changed department lock")
    lock, report = load_snapshot(LOCK), load_snapshot(REVIEW)
    host, pair = lock["host"], lock["baseline"]
    cold_pairs.verify_capture(host, pair)
    annual = peers(host)
    if (
        lock["calibration"] != cold_reference.DIGEST
        or lock["inputs"] != cold_cadence.DIGEST
        or lock["peerAnnual2025"] != annual
        or len(annual) != 3
        or not pair["site"]["icp"]
    ):
        raise ValueError("Different public control or comparison set")
    for month, days in (("2026-10", 31), ("2026-11", 30)):
        expected = {
            name: round(pair[name]["estimate"] * days / 30) for name in ("primary", "challenger")
        }
        expected["department"] = round(median(annual.values()) * days / 365)
        if lock["months"][month] != expected:
            raise ValueError("Changed prediction or monthly scaling")
    value = evidence(lock, report)
    if cache:
        for part, file in (("announcement", "2026-10.html"), ("chart", "column.html")):
            raw = (cache / file).read_bytes()
            if sha256(raw).hexdigest() != report[part]["sha256"]:
                raise ValueError("Local document differs")
            if part == "chart" and chart(raw) != report["display"]:
                raise ValueError("Figure differs from chart")
    return {
        "source": report["attribution"],
        "approximatePV": value,
        "estimates": lock["months"][lock["priority"]],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Optional local document directory")
    print(verify(parser.parse_args().cache))
