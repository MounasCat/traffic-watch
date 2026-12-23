"""Bracket increments of the publisher's EdgeOne series from pinned GitHub data.

The offline manifest has no host-level truth labels. --download checks only
public, immutable GitHub snapshots. It never contacts a counting endpoint.
"""

import argparse
import json
import re
import time
from datetime import datetime, timedelta, timezone
from hashlib import sha1, sha256
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener

MANIFEST = Path(__file__).resolve().parents[1] / "data/studies/legado-bounds.json"
EXPECTED = "a0b59aa292f81cb0edc5c0dd0d7e66cb8e73d295a4371a99779465b8068eaaa5"
HOST = "legado.erchuang.online"
PREFIX = "https://raw.githubusercontent.com/CCSSNE/legado-wiki/"
SHANGHAI = timezone(timedelta(hours=8))
STATS = "data/stats.json"
SCRIPT = "scripts/update-stats.mjs"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def blob(raw):
    return sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest()


def digest(data):
    return sha256((json.dumps(data, separators=(",", ":")) + "\n").encode()).hexdigest()


def readings(rows, *, consecutive):
    previous = None
    output = []
    for at, runs, raw in rows:
        check(re.fullmatch(r"2026-\d\d-\d\d \d\d:\d\d", at), "Expected 2026 local minute")
        stamp = datetime.fromisoformat(at).replace(tzinfo=SHANGHAI)
        check(type(raw) is int and type(runs) is int and 0 < runs <= raw, "Invalid counters")
        # One automatic check adds one hit to this series. The combined
        # front-end view subtracts twice as much because it sums two sites.
        net = raw - runs
        if previous:
            last, n, adjusted = previous
            check(last < stamp, "Missing timestamp order or repeated minute")
            check(runs > n and (not consecutive or runs == n + 1), "Invalid sample sequence")
            check(net >= adjusted, "Observed reset after automatic-hit correction")
        previous = stamp, runs, net
        output.append(previous)
    check(len(output) >= 8, "Incomplete archive")
    return output


def brackets(series):
    by_month = {}
    selected = []
    for m in range(9, 13):
        start = datetime(2026, m, 1, tzinfo=SHANGHAI)
        # A snapshot at 00:00 has only minute resolution and is not a
        # measured midnight total. Exclude it as an exact boundary.
        before = [x for x in series if x[0] < start]
        after = [x for x in series if x[0] > start]
        check(before and after, "Missing month-edge observation")
        pair = before[-1], after[0]
        by_month[m] = pair[0][2], pair[1][2]
        for stamp, n, net in pair:
            selected.append([stamp.strftime("%Y-%m-%d %H:%M"), n, net + n])
    ranges = {}
    for m in range(9, 12):
        a, b = by_month[m]
        c, d = by_month[m + 1]
        check(a <= b <= c <= d, "Overlapping boundary brackets")
        ranges[f"2026-{m:02d}"] = {"lower": c - b, "upper": d - a}
    return selected, ranges


def audit(rows):
    series = readings(rows, consecutive=True)
    selected, ranges = brackets(series)
    coverage = {}
    for key in ranges:
        times = [stamp for stamp, _, _ in series if stamp.strftime("%Y-%m") == key]
        first = datetime.fromisoformat(key + "-01").date()
        last = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
        dates = {first + timedelta(days=i) for i in range((last - first).days)}
        missing = sorted(dates - {t.date() for t in times})
        coverage[key] = {"records": len(times), "missingDates": [str(day) for day in missing]}
    return {
        "sourceRows": len(series),
        "projectionSha256": digest(rows),
        "calendarCoverage": coverage,
        "edgeReadings": selected,
        "conditionalBounds": ranges,
    }


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("A pinned archive moved")


def fetch(pin, path):
    check(re.fullmatch("[0-9a-f]{40}", pin["sha"]), "Invalid GitHub snapshot")
    check(
        path in (SCRIPT, STATS, "index.html", "backup-status.html", "README.md"), "Unexpected path"
    )
    url = PREFIX + pin["sha"] + "/" + path
    req = Request(url, headers={"User-Agent": "TrafficWatch/1.0 (verify public aggregates)"})
    with build_opener(NoRedirect()).open(req, timeout=30) as response:
        check(response.status == 200 and response.url == url, "Unexpected source or status")
        raw = response.read(1_000_001)
    check(len(raw) <= 1_000_000 and blob(raw) == pin["files"][path], "File digest mismatch")
    return raw


def read_source(raw, pin):
    check(sha256(raw).hexdigest() == pin["sourceSha256"], "Wrong aggregate file")
    parsed = json.loads(raw)
    check(parsed["meta"] == pin["meta"], "Archive run count changed")
    rows = [[r["time"], r["runs"], r["edgeone"]["pv"]] for r in parsed["records"]]
    check(rows[-1][1] == pin["meta"]["runs"], "Incomplete final run")
    return rows


def verify_scripts(scripts):
    source = scripts[SCRIPT]
    checks = [
        "timeZone: 'Asia/Shanghai'",
        "time: nowKey()",
        "const runs = meta.runs + 1;",
        "['site_pv', 'pv']",
        "referer: 'https://" + HOST + "/'",
        "edgeone: values.edgeone",
    ]
    check(all(term in source for term in checks), "Unknown timestamp, correction or site scope")
    home = scripts["index.html"]
    check(
        "(record.edgeone?.pv ?? 0) - (record.runs || 0)" in home
        and "busuanzi.pure.mini.js" in home,
        "Unresolved display correction or tracking",
    )
    check("busuanzi" not in scripts["backup-status.html"], "Review secondary page scope")
    check("https://" + HOST + "/" in scripts["README.md"], "Mirror designation missing")


def verify_download(data):
    pins = data["pins"]
    latest = pins["dec"]
    rows = read_source(fetch(latest, STATS), latest)
    check(audit(rows) == data["audit"], "Aggregate audit mismatch")
    for month in ["aug", "sep", "oct", "nov"]:
        time.sleep(2)
        pin = pins[month]
        early = read_source(fetch(pin, STATS), pin)
        check(early == rows[: len(early)], "Earlier readings changed")
        check(pin["files"][SCRIPT] == latest["files"][SCRIPT], "Collector changed at snapshot")
    scripts = {}
    for path in [SCRIPT, "index.html", "backup-status.html", "README.md"]:
        time.sleep(2)
        scripts[path] = fetch(latest, path).decode()
    verify_scripts(scripts)


def verify_offline():
    raw = MANIFEST.read_bytes()
    check(sha256(raw).hexdigest() == EXPECTED, "Unexpected manifest")
    data = json.loads(raw)
    check(data["referenceHost"] == HOST and data["strictEligible"] is False, "Scope changed")
    report = data["audit"]
    observed = report["edgeReadings"]
    selected, ranges = brackets(readings(observed, consecutive=False))
    check(
        selected == observed and ranges == report["conditionalBounds"],
        "Boundary arithmetic changed",
    )
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--download", action="store_true", help="Verify immutable public GitHub files"
    )
    args = parser.parse_args()
    evidence = verify_offline()
    if args.download:
        verify_download(evidence)
    print(HOST, "owner series only, conditional bounds", evidence["audit"]["conditionalBounds"])
