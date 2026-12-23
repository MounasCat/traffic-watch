"""Build the calendar-month lookup from the pinned daily panel and ACPM evidence."""

import argparse
import gzip
import json
from calendar import monthrange
from collections import Counter
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path

from .io import json_bytes, write_json
from .wiki_panel import HOST

ROOT = Path(__file__).resolve().parents[1]
LIVE = ROOT / "live/src/data"
OUTPUT = LIVE / "monthly-history.json"
SAFE_INTEGER = 2**53 - 1


def check_count(value):
    if type(value) is not int or not 0 <= value <= SAFE_INTEGER:
        raise ValueError("Pageviews must be a nonnegative safe integer")
    return value


def calendar(start, end):
    """Yield complete months and half-open offsets. Never extrapolate partial edges."""
    current = start.replace(day=1)
    while current <= end:
        after = current + timedelta(days=monthrange(current.year, current.month)[1])
        if current >= start and after <= end + timedelta(days=1):
            yield current.isoformat()[:7], (current - start).days, (after - start).days
        current = after


def aggregate(values, windows):
    result = []
    for _, left, right in windows:
        cells = values[left:right]
        if len(cells) != right - left:
            raise ValueError("Truncated series")
        # Zero is an observation. One unknown day invalidates the entire month.
        result.append(None if None in cells else check_count(sum(map(check_count, cells))))
    return result


def wikimedia(payload, manifest):
    digest = sha256(payload).hexdigest()
    if digest != manifest["panelSHA256"]:
        raise ValueError("Wikimedia panel digest mismatch")
    panel = json.loads(payload)
    rows = panel["rows"]
    start, end = (date.fromisoformat(panel[k]) for k in ("start", "end"))
    windows = list(calendar(start, end))
    if (
        not windows
        or panel["start"] != manifest["start"]
        or panel["end"] != manifest["end"]
        or set(rows) != set(manifest["responseSHA256"])
        or len(rows) != manifest["series"]
    ):
        raise ValueError("Unexpected Wikimedia coverage")
    days = 0
    projects = {}
    for host, values in sorted(rows.items()):
        if not HOST.fullmatch(host) or len(values) != (end - start).days + 1:
            raise ValueError("Unexpected Wikimedia host or dates")
        days += sum(value is not None for value in values)
        totals = aggregate(values, windows)
        if any(value is not None for value in totals):
            projects[host] = totals
    if days != manifest["days"]:
        raise ValueError("Unexpected day count")
    return {
        "panelSHA256": digest,
        "months": [month for month, _, _ in windows],
        "projects": projects,
    }


def verified_publishers(archive, current):
    """Accept only archived publisher/profile pairs with a unique single domain."""
    publishers = current["published"]
    counts = Counter(h for row in publishers for h in set(row["domains"]))
    single = {
        row["domains"][0]
        for row in publishers
        if len(row["domains"]) == 1 and counts[row["domains"][0]] == 1
    }
    output = {}
    for item in archive["rows"]:
        if item["verified"] is not True:
            continue
        host, month = item["domain"], item["month"]
        if (
            host not in single
            or host in archive["excluded"]
            or date.fromisoformat(month + "-01").isoformat()[:7] != month
            or month >= current["start"][:7]
            or month in output.get(host, {})
        ):
            raise ValueError("Ambiguous publisher or reporting month")
        output.setdefault(host, {})[month] = check_count(item["pv"])
    return output


def build():
    wiki = ROOT / "data/wiki"
    data = wikimedia(
        gzip.decompress((wiki / "daily.json.gz").read_bytes()),
        json.loads((wiki / "sources.json").read_bytes()),
    )
    data["publishers"] = verified_publishers(
        json.loads((ROOT / "data/studies/lean-archive.json").read_bytes()),
        json.loads((LIVE / "sectors.json").read_bytes()),
    )
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify the tracked export")
    args = parser.parse_args()
    data = build()
    if args.check:
        if OUTPUT.read_bytes() != json_bytes(data):
            raise SystemExit("Rebuild the calendar-month export")
    else:
        write_json(OUTPUT, data)
    rows = data["projects"]
    complete = sum(v is not None for series in rows.values() for v in series)
    previous = sum(map(len, data["publishers"].values()))
    print(f"{complete} complete months across {len(rows)} Wikimedia projects")
    print(f"{previous} verified archived ACPM months")


if __name__ == "__main__":
    main()
