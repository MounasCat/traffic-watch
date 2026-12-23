"""Check a publisher's two public GA4 daily reports and aggregate five complete months.

The reports share one data source. They are a revision check, not independent
measurements or publisher-supplied calendar-month totals. Only ga4.daily date
and screenPageViews are retained. No source, path or crawler details are saved.
"""

import argparse
import calendar
import hashlib
import json
import re
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPO = "gaskhuang/zonetech-tracker"
REV = "24e7a3fa9da39cd4ffda2485b5e21e72e9d176c7"
SOURCES = {
    "2026-12-15": "809354905901e2603fce2265f85c87de7544fbc2",
    "2026-12-23": "b8de574d2aa91289ccdf29f8c5152c68fc3b7a83",
}
DIGEST = "aa2ca1534d63681bc8eb6d5008b0d1651d8eb68e0fdf4f203ed2181f6744aab9"
HOME = "zonetech.tw"
METRIC = "screenPageViews"
FIRST, END = date(2026, 7, 1), date(2026, 12, 1)
CALENDAR = [(FIRST + timedelta(days=i)).isoformat() for i in range((END - FIRST).days)]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def url(report):
    if report not in SOURCES:
        raise ValueError("Unpinned source")
    return f"https://raw.githubusercontent.com/{REPO}/{REV}/docs/data/{report}.json"


def digest(pairs):
    return hashlib.sha256(json.dumps(pairs, separators=(",", ":")).encode()).hexdigest()


def rows_for_report(report, rows):
    """Retain calendar dates exactly as assigned by the publisher's GA4 property."""
    days = {}
    for row in rows:
        day = row["date"]
        parsed = date.fromisoformat(day)
        if parsed.isoformat() != day:
            raise ValueError("Date is not canonical")
        if not FIRST <= parsed < END:
            continue
        value = row[METRIC]
        # The published JSON writes integral GA4 counts with a .0 suffix.
        # Require an exact integer in decimal arithmetic before normalizing.
        if type(value) is Decimal:
            if not value.is_finite() or not 0 < value < 2**53 or value != value.to_integral_value():
                raise ValueError("Nonintegral page view count")
            value = int(value)
        if day in days or type(value) is not int or value <= 0:
            raise ValueError(f"Duplicate day or non-positive count in {report}")
        days[day] = value
    if sorted(days) != CALENDAR:
        raise ValueError("Missing days")
    return [[d, days[d]] for d in CALENDAR]


def collect(report):
    req = Request(url(report), headers={"User-Agent": "TrafficWatch public aggregate verification"})
    with build_opener(NoRedirect()).open(req, timeout=30) as response:
        raw = response.read(2_000_001)
    header = f"blob {len(raw)}\0".encode("ascii")
    blob_id = hashlib.sha1(header + raw, usedforsecurity=False).hexdigest()
    if blob_id != SOURCES[report]:
        raise ValueError("Git blob does not match the locked report")
    # Decode only the pinned GA4 daily array. Other report sections are outside this study.
    text = raw.decode()
    start = re.search(
        r'"ga4"\s*:\s*\{\s*"data_date"\s*:\s*"(\d{4}-\d{2}-\d{2})"\s*,\s*"daily"\s*:\s*',
        text,
    )
    if not start or date.fromisoformat(start[1]) != date.fromisoformat(report) - timedelta(days=1):
        raise ValueError("Unexpected publisher reporting date")
    rows, _ = json.JSONDecoder(parse_float=Decimal).raw_decode(text, start.end())
    return rows_for_report(report, rows)


def validate(data):
    if set(data) != set(SOURCES):
        raise ValueError("Expected both December reports")
    for report, pairs in data.items():
        if len(pairs) != len(CALENDAR):
            raise ValueError("Incomplete calendar")
        for day, row in zip(CALENDAR, pairs, strict=True):
            if (
                not isinstance(row, list)
                or len(row) != 2
                or row[0] != day
                or type(row[1]) is not int
                or row[1] <= 0
            ):
                raise ValueError("Invalid date or count")
        if digest(pairs) != DIGEST:
            raise ValueError(f"Changed aggregate from {report}")
    if data["2026-12-23"] != data["2026-12-15"]:
        raise ValueError("Report revisions do not agree")
    return data["2026-12-23"]


def public_result(data):
    pairs = validate(data)
    by_month = {}
    for month in range(7, 12):
        name = f"2026-{month:02d}"
        counts = [n for day, n in pairs if day[:7] == name]
        if len(counts) != calendar.monthrange(2026, month)[1]:
            raise ValueError("Incomplete month")
        by_month[name] = {"days": len(counts), METRIC: sum(counts)}
    base = f"https://github.com/{REPO}/blob/{REV}"
    return {
        "host": HOME,
        "metric": METRIC,
        "scope": "Unfiltered GA4 property. Individual hostname and property timezone unconfirmed.",
        "eligibility": "Auxiliary only. Two revisions of the same source agree for all 153 days.",
        "sources": [{"url": url(d), "gitBlob": s} for d, s in SOURCES.items()],
        "publisher": f"{base}/README.md#L3",
        "collection": f"{base}/scripts/fetch_ga4.py#L46-L61",
        "dailySha256": DIGEST,
        "months": by_month,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--file", type=Path, help="A pair of stripped daily arrays")
    mode.add_argument("--fetch", action="store_true", help="Replay the two fixed public reports")
    args = parser.parse_args()
    data = (
        {report: collect(report) for report in SOURCES}
        if args.fetch
        else json.loads(args.file.read_bytes())
    )
    result = public_result(data)
    manifest = Path(__file__).resolve().parents[1] / "data/studies/zonetech-views.json"
    if result != json.loads(manifest.read_bytes()):
        raise ValueError("Changed publisher totals or scope")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
