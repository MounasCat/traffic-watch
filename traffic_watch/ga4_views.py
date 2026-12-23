"""Rebuild an auxiliary GA4 series from the site's pinned public daily report.

Pass the original JSON path to replay offline, or --fetch to read that one
public file. This report does not have Umami's exact-host and timezone guarantees.
"""

import argparse
import calendar
import hashlib
import json
from datetime import date
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPO = "frank890417/taiwan-md"
REVISION = "382d7859652357137e00539c0e2ee6387aedf78f"
FILE = "public/api/dashboard-analytics-history.json"
SOURCE = f"https://raw.githubusercontent.com/{REPO}/{REVISION}/{FILE}"
SHA256 = "682d3f3c6538c82ae0df08a931e331c1cb7d4cdaa1d7a921142b0f29728fa9f9"
BLOB = "5700d9c688912aa78399561e3e7ce4051eab7ae0"
METRIC = "screenPageViews"
FIRST, LAST = "2025-12-23", "2026-12-22"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch():
    request = Request(SOURCE, headers={"User-Agent": "TrafficWatch public evidence replay"})
    with build_opener(NoRedirect()).open(request, timeout=25) as response:
        return response.read(1_000_001)


def _unique_object(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("Duplicate field in the publisher report")
    return record


def aggregate(series):
    """Sum only complete positive months. Never fill missing days with zero."""
    if (series["startDate"], series["endDate"]) != (FIRST, LAST):
        raise ValueError("Unexpected reporting period")
    values = {}
    for item in series["daily"]:
        day, count = item["date"], item[METRIC]
        if day in values or date.fromisoformat(day).isoformat() != day or not FIRST <= day <= LAST:
            raise ValueError("Missing or duplicate date, or date outside report")
        if type(count) is not int or count < 0:
            raise ValueError("Invalid daily page count")
        values[day] = count
    total = series["totals"][METRIC]
    if type(total) is not int or sum(values.values()) != total:
        raise ValueError("Published full-period total does not reconcile")

    result = {}
    for month in range(4, 12):
        key = f"2026-{month:02d}"
        length = calendar.monthrange(2026, month)[1]
        days = [values.get(f"{key}-{i:02d}", 0) for i in range(1, length + 1)]
        if min(days) < 1:
            raise ValueError(f"Incomplete month {key}")
        result[key] = {"days": length, METRIC: sum(days)}
    return result


def verify(data):
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Source SHA-256 mismatch")
    # The Git blob identifier locates the same file in the owner's repository.
    prefix = f"blob {len(data)}\0".encode("ascii")
    if hashlib.sha1(prefix + data, usedforsecurity=False).hexdigest() != BLOB:
        raise ValueError("Git blob ID mismatch")
    document = json.loads(data, object_pairs_hook=_unique_object)
    months = aggregate(document["ga"])
    return {
        "host": "taiwan.md",
        "scope": "Publisher GA4 property, no hostname filter or documented property timezone",
        "metric": METRIC,
        "eligibility": "Auxiliary only. No independently reported calendar-month total.",
        "publishedAt": document["generatedAt"],
        "source": SOURCE,
        "sha256": SHA256,
        "gitBlob": BLOB,
        "collection": f"https://github.com/{REPO}/blob/{REVISION}/scripts/tools/fetch-analytics-history.py#L94-L114",
        "description": f"https://github.com/{REPO}/blob/{REVISION}/docs/pipelines/DATA-REFRESH-PIPELINE.md#L238",
        "fullPeriod": {
            "start": FIRST,
            "end": LAST,
            "publishedDailyRows": len(document["ga"]["daily"]),
            "matchesPublishedTotal": True,
        },
        "months": months,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path, help="Original publisher JSON")
    source.add_argument("--fetch", action="store_true", help="Download the pinned public JSON")
    args = parser.parse_args()
    data = fetch() if args.fetch else args.file.read_bytes()
    actual = verify(data)
    packaged = Path(__file__).resolve().parents[1] / "data/studies/ga4-views.json"
    if json.loads(packaged.read_bytes()) != actual:
        raise ValueError("Publisher report and auxiliary release differ")
    print(json.dumps(actual, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
