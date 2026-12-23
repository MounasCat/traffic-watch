"""Replay two UTC months of Playlist Out web PV from published aggregates.

Run with no flags to check the packaged month totals offline. --download reads
the single pinned public archive into memory. --raw also verifies its 63 source
snapshots. --stdin accepts a byte-for-byte copy instead of an HTTP request.
No external data files or credentials are created.
"""

import argparse
import hashlib
import json
import sys
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.request import Request, urlopen

SUMMARY = Path(__file__).resolve().parents[1] / "live/src/data/playlist-utc.json"
SUMMARY_SHA256 = "b56f3dacdd68831d45dacf8731f7c6bd4c171fd5590899702e6b1e4fdc68ac33"
BASE = "https://raw.githubusercontent.com/LengxiQwQ/playlistout/2ce17c30393aab6261ccc13fc38a61f9b4e040da/insights/"
FIRST, END = date(2026, 10, 1), date(2026, 12, 1)
LIMIT = 1_000_000
FIELDS = ("fetched_at", "total_page_views", "page_views_today")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checksum(value):
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n"
    return digest(canonical.encode("utf-8"))


def require(valid, reason):
    if not valid:
        raise ValueError(reason)


def count(number):
    require(type(number) is int and 0 <= number < 2**53, "Expected a nonnegative integer")
    return number


def utc_time(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(parsed.tzinfo == UTC, "Unexpected timezone")
    return parsed


def read_summary():
    raw = SUMMARY.read_bytes()
    require(digest(raw) == SUMMARY_SHA256, "Summary checksum mismatch")
    doc = json.loads(raw)
    require(doc["source"] == BASE + "traffic.json", "Unpinned source URL")
    require(doc["timezone"] == "UTC", "Only UTC-supported months are eligible")
    totals = doc["midnightTotals"]
    months = {
        f"2026-{m:02}": count(totals[f"2026-{m + 1:02}-01"]) - count(totals[f"2026-{m:02}-01"])
        for m in (10, 11)
    }
    require(months == doc["monthlyPageviews"], "Endpoint subtraction mismatch")
    require(checksum(months) == doc["monthlySha256"], "Monthly checksum mismatch")
    return doc


def download(relative):
    url = BASE + relative
    req = Request(url, headers={"User-Agent": "TrafficWatch/1.0 (public aggregate replay)"})
    with urlopen(req, timeout=25) as response:
        require(response.status == 200 and response.url == url, "Unexpected upstream response")
        data = response.read(LIMIT + 1)
    require(len(data) <= LIMIT, "Oversized source document")
    return data


def project(source, summary):
    require(digest(source) == summary["sourceSha256"], "Source archive checksum mismatch")
    # Other top-level objects describe the GitHub repository, not the website.
    rows = [
        {k: r[k] for k in FIELDS}
        for r in json.loads(source)["website_snapshots"]
        if FIRST <= utc_time(r["fetched_at"]).date() <= END
    ]
    require(len(rows) == summary["observations"], "Unexpected snapshot count")
    require(checksum(rows) == summary["websiteProjectionSha256"], "Projection checksum mismatch")
    return rows


def reconstruct(rows, summary):
    midnight, partial = {}, {}
    duplicate_days = []
    previous_at = None
    previous_total = 0
    for row in rows:
        stamp = utc_time(row["fetched_at"])
        day = stamp.date()
        total = count(row["total_page_views"])
        today = count(row["page_views_today"])
        require(previous_at is None or stamp > previous_at, "Out-of-order observations")
        require(total >= max(today, previous_total), "Cumulative counter regressed")
        previous_at, previous_total = stamp, total

        # Both values are measured in one query. All of today's events cancel.
        baseline = total - today
        if day in midnight:
            require(midnight[day] == baseline, "Conflicting midnight boundaries")
            duplicate_days.append(day)
        midnight[day] = baseline
        partial[day] = max(partial.get(day, 0), today)

    expected = [FIRST + timedelta(days=i) for i in range((END - FIRST).days + 1)]
    require(list(midnight) == expected, "Missing or additional UTC dates")
    require(len(midnight) == summary["distinctUtcMidnights"], "UTC date count mismatch")
    require(duplicate_days == [date(2026, 10, 11)], "Unexpected repeated boundary")
    for day, value in summary["midnightTotals"].items():
        require(midnight[date.fromisoformat(day)] == value, "Month boundary mismatch")

    daily = {}
    for before, after in zip(expected, expected[1:], strict=False):
        increment = midnight[after] - midnight[before]
        require(increment > 0 and increment >= partial[before], "Invalid daily PV change")
        daily[before.isoformat()] = increment
    require(len(daily) == summary["days"], "Incomplete day count")
    require(checksum(daily) == summary["dailySha256"], "Daily checksum mismatch")
    for month, value in summary["monthlyPageviews"].items():
        require(
            sum(v for d, v in daily.items() if d.startswith(month)) == value, "Month sum mismatch"
        )


def check_originals(rows, summary, read=download):
    originals = []
    for row in rows:
        stamp = utc_time(row["fetched_at"])
        path = stamp.strftime("raw/%Y%m%dT%H%M%SZ.json")
        if read is download:
            time.sleep(1.5)
        captured = json.loads(read(path))
        web = captured["data"]["website_stats"]
        generated = utc_time(web["generatedAt"])
        require(captured["fetched_at"] == row["fetched_at"], "Snapshot timestamp mismatch")
        require(generated.date() == stamp.date(), "Cross-day snapshot")
        require(abs((generated - stamp).total_seconds()) < 18, "Unexpected fetch lag")
        require(web["launchedAt"] == "2026-09-12", "Unexpected launch date")
        require(count(web["totalPageViews"]) == row["total_page_views"], "Total differs")
        require(count(web["pageViewsToday"]) == row["page_views_today"], "Daily value differs")
        fields = ("generatedAt", "launchedAt", "totalPageViews", "pageViewsToday")
        originals.append({"fetched_at": captured["fetched_at"], **{k: web[k] for k in fields}})
    require(checksum(originals) == summary["rawProjectionSha256"], "Raw projection mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--download", action="store_true", help="Read the pinned public archive")
    modes.add_argument(
        "--stdin", action="store_true", help="Read the public archive on standard input"
    )
    parser.add_argument(
        "--raw", action="store_true", help="Also download individual public snapshots"
    )
    args = parser.parse_args()
    summary = read_summary()
    if args.download or args.stdin or args.raw:
        source = sys.stdin.buffer.read(LIMIT + 1) if args.stdin else download("traffic.json")
        rows = project(source, summary)
        reconstruct(rows, summary)
        print("Archive, website projection and 61 daily increments verified")
        if args.raw:
            check_originals(rows, summary)
            print("63 raw website-stat snapshots verified")
    else:
        print("Packaged summary and boundary arithmetic verified offline")
    print("Playlist Out web PV (UTC)", summary["monthlyPageviews"])


if __name__ == "__main__":
    main()
