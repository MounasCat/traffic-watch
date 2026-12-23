"""Reconcile PGSTY's public GA4 hostname totals. All validation runs offline."""

import argparse
import csv
import hashlib
import io
import json
import re
from calendar import monthrange
from collections import Counter
from datetime import date
from pathlib import Path

INPUT = Path(__file__).resolve().parents[1] / "data/studies/pgsty-months.json"
REVISION = "f7e98f7e6bed673bb876bee63dd6188a091cb4a7"
BLOB = f"https://github.com/pgsty/pgsty.com/blob/{REVISION}/"
RAW = f"https://raw.githubusercontent.com/pgsty/pgsty.com/{REVISION}/docs/impact-evidence/"
FILES = {
    "ga_monthly.csv": "8608f518240bd6db52e23308692dee3a0d25b95729fdc5c3d364e7b4c9c4c1a7",
    "ga_sites.csv": "7824675359449f33efa5867b8b6b00e762356bd18c46a4bae657abc1f9758e0e",
}
# Pin the normalized values too, so a check without the CSVs still detects changed records.
SITES_SHA256 = "bf6800c633a176666ac800d66d58dc7408ddc697bddc964cd49c9c2e9de2c67a"


def metadata():
    return {
        "publisher": "PGSTY",
        "metric": "GA4 screenPageViews",
        "scope": "One related ecosystem, including founder sites. Totals per exact hostname.",
        "timezone": None,
        "method": (
            "Publisher sums daily views, retaining repeats. On the 2026-09-09 pgsql.cc "
            "migration overlap it kept the higher stream count. No daily event log or "
            "reporting timezone was published."
        ),
        "changes": (
            "Selected complete calendar months, indexed by hostname and month. "
            "Line numbers refer to ga_monthly.csv including the header. Missing months stay absent."
        ),
        "license": "CC BY 4.0",
        "licenseUrl": "https://creativecommons.org/licenses/by/4.0/",
        "source": {
            "archive": BLOB + "docs/impact-evidence/ga_monthly.csv",
            "method": BLOB + "data/impact/data.yaml",
            "license": BLOB + "LICENSE",
            "downloads": {
                name: {"url": RAW + name, "sha256": digest} for name, digest in FILES.items()
            },
        },
    }


def read_csv(folder, name, columns):
    raw = (Path(folder) / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != FILES[name]:
        raise ValueError(f"Publisher file changed: {name}")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""))
    if reader.fieldnames != columns.split():
        raise ValueError(f"Unexpected headings in {name}")
    return reader


def full_month(row):
    """Check endpoints as well as coverage. An interior gap also disqualifies a month."""
    month = row["month"]
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise ValueError("Invalid month")
    first = date.fromisoformat(month + "-01")
    days = monthrange(first.year, first.month)[1]
    last = first.replace(day=days)
    start, end = date.fromisoformat(row["start"]), date.fromisoformat(row["end"])
    recorded = int(row["recorded_days"])
    if not first <= start <= end <= last or not 0 < recorded <= (end - start).days + 1:
        raise ValueError("Invalid reporting window")
    return start == first and end == last and recorded == days


def from_archive(folder):
    """Reconcile coverage over all 239 rows, including 62 excluded partial months."""
    index = read_csv(folder, "ga_sites.csv", "name start end recorded_days streams last_synced")
    sites = {}
    for row in index:
        host = row["name"]
        if host in sites:
            raise ValueError("Duplicate hostname")
        sites[host] = row

    rows = read_csv(folder, "ga_monthly.csv", "site month views recorded_days start end")
    seen = set()
    covered = Counter()
    accepted = {}
    for row in rows:
        host, month = row["site"], row["month"]
        if host not in sites or (host, month) in seen or not row["views"].isdigit():
            raise ValueError("Invalid hostname, month or pageview count")
        seen.add((host, month))
        days = int(row["recorded_days"])
        covered[host] += days
        if full_month(row):
            site = accepted.setdefault(host, {"streams": int(sites[host]["streams"]), "months": {}})
            site["months"][month] = {
                "pageviews": int(row["views"]),
                "days": days,
                "line": rows.line_num,
            }
    if any(covered[h] != int(row["recorded_days"]) for h, row in sites.items()):
        raise ValueError("Reported days disagree with the hostname inventory")
    return accepted


def validate(data, cache=None):
    """Validate the compact snapshot. Optionally rebuild it from both pinned publisher files."""
    if not isinstance(data, dict) or "sites" not in data:
        raise ValueError("Expected a PGSTY monthly snapshot")
    if {k: v for k, v in data.items() if k != "sites"} != metadata():
        raise ValueError("Unexpected PGSTY source or measurement scope")
    sites = data["sites"]
    canonical = json.dumps(sites, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if hashlib.sha256(canonical.encode()).hexdigest() != SITES_SHA256:
        raise ValueError("Changed PGSTY monthly records")
    if cache is not None and from_archive(cache) != sites:
        raise ValueError("Published totals disagree with the pinned CSVs")
    return sites


def load_months(cache=None):
    return validate(json.loads(INPUT.read_text(encoding="utf-8")), cache)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Directory containing both original CSVs")
    parser.add_argument("--urls", action="store_true", help="Print download URLs without fetching")
    parser.add_argument("--check", action="store_true", help="Verify saved months (default)")
    args = parser.parse_args()
    if args.urls:
        for name in FILES:
            print(RAW + name)
        return
    sites = load_months(args.cache)
    print(
        f"PGSTY: {len(sites)} hosts, {sum(len(s['months']) for s in sites.values())} complete months"
    )


if __name__ == "__main__":
    main()
