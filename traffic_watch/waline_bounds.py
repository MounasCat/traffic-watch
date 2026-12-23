"""Bound a Shanghai calendar month's counter increment without interpolating it.

Offline mode uses the bracketing readings and checksums in waline-bounds.json.
Online mode verifies the publisher's immutable data file, all 195 observations,
the source clock and the separation between PV and deduplicated UV.
"""

import argparse
import json
import math
import re
import time
from datetime import UTC, datetime, timedelta, timezone
from hashlib import sha1, sha256
from pathlib import Path
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1] / "data/studies"
MANIFEST_SHA256 = "4e566eeeba8bf16f34058bb3e44a7796fb79ca32eab62b509c01319f888e6df9"
FROZEN = ROOT / "waline-bounds.json"
SHANGHAI = timezone(timedelta(hours=8))  # In 2026 Asia/Shanghai is UTC+08 throughout.
HOST = "www.awakefantasy.top"
REPO = "AwakeFantasy/My_Blog"
BASE = f"https://raw.githubusercontent.com/{REPO}/"
UA = "TrafficWatch/1.0 (anonymous aggregate verification; github.com/MounasCat/traffic-watch)"


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sha(value):
    return sha256(value).hexdigest()


def digest(value):
    return sha(
        (
            json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n"
        ).encode()
    )


def git_blob(raw):
    return sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest()


def readings(records):
    previous = None
    values = []
    for r in records:
        iso = r["capturedAt"]
        check(
            re.fullmatch(r"2026-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z", iso),
            "UTC capture time required",
        )
        local = datetime.fromisoformat(iso[:-1] + "+00:00").astimezone(SHANGHAI)
        check(
            local.date().isoformat() == r["date"], "Publisher day disagrees with Shanghai timestamp"
        )
        value = r["pv"]
        check(type(value) is int and value >= 0, "Expected integer PV")
        if previous:
            t, pv = previous
            check(
                t < local and t.date() != local.date(), "Counter dates out of order or duplicated"
            )
            check(value >= pv, "Counter reset detected, do not difference through a reset")
        previous = (local, value)
        values.append(previous)
    check(len(values) >= 4, "Missing bracketing observations")
    return values


def bounds(values):
    # An observation just before midnight has at most the midnight total.
    # The first subsequent snapshot has at least that total. Subtract the
    # opposing extremes to obtain conservative bounds on the monthly change.
    anchors = {}
    for month in range(7, 13):
        boundary = datetime(2026, month, 1, tzinfo=SHANGHAI)
        left = [(t, pv) for t, pv in values if t < boundary]
        right = [(t, pv) for t, pv in values if t > boundary]
        check(left and right, "Missing bracket around month boundary")
        before = left[-1]
        after = right[0]
        check(
            boundary - before[0] < timedelta(days=1) and after[0] - boundary < timedelta(days=1),
            "No adjacent-day counter reading",
        )
        anchors[month] = (before, after)
    result = {}
    for month in range(7, 12):
        (_, a), (_, b) = anchors[month]
        (_, c), (_, d) = anchors[month + 1]
        check(a <= b <= c <= d, "Unexpected counter order")
        result[f"2026-{month:02}"] = {"lower": c - b, "upper": d - a}
    selected = [
        {
            "capturedAt": t.astimezone(UTC)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z"),
            "date": t.date().isoformat(),
            "pv": n,
        }
        for pair in anchors.values()
        for t, n in pair
    ]
    return selected, result


def audit(records):
    values = readings(records)
    left, right = values[0][0].date(), values[-1][0].date()
    observed = {t.date() for t, _ in values}
    days = {(left + timedelta(days=n)) for n in range((right - left).days + 1)}
    selected, result = bounds(values)
    return {
        "snapshotCount": len(values),
        "calendarDays": len(days),
        "firstDate": left.isoformat(),
        "lastDate": right.isoformat(),
        "missingDays": [d.isoformat() for d in sorted(days - observed)],
        "projectedSha256": digest(records),
        "boundaryReadings": selected,
        "bounds": result,
    }


def error_range(prediction, lower, upper):
    check(
        math.isfinite(prediction) and prediction > 0 and 0 < lower <= upper, "Positive PV required"
    )
    return max(1, lower / prediction, prediction / upper), max(
        prediction / lower, upper / prediction
    )


class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("A pinned publication moved")


def fetch(url):
    check(
        url.startswith(
            (
                BASE,
                "https://api.github.com/repos/" + REPO + "/git/trees/",
                "https://raw.githubusercontent.com/walinejs/waline/",
            )
        ),
        "Unexpected domain",
    )
    request = Request(url, headers={"User-Agent": UA})
    with build_opener(RejectRedirect()).open(request, timeout=30) as response:
        check(response.status == 200 and response.url == url, "Expected the pinned endpoint")
        raw = response.read(2_000_001)
    check(len(raw) <= 2_000_000, "Oversized source")
    return raw


def verify_offline():
    payload = FROZEN.read_bytes()
    check(sha(payload) == MANIFEST_SHA256, "Changed manifest")
    data = json.loads(payload)
    check(
        data["host"] == HOST
        and data["strictEligible"] is False
        and data["reportedTimezone"] == "Asia/Shanghai",
        "Review source scope",
    )
    info = data["audit"]
    anchors, result = bounds(readings(info["boundaryReadings"]))
    check(
        anchors == info["boundaryReadings"] and result == info["bounds"],
        "Counter arithmetic mismatch",
    )
    check(
        info["calendarDays"] == info["snapshotCount"] + len(info["missingDays"]),
        "Invalid coverage count",
    )
    return data


def verify_records(raw, data):
    check(sha(raw) == data["sourceSha256"], "Publisher archive hash changed")
    items = json.loads(raw)
    check(all(v["source"] == "waline" for v in items), "Mixed counters")
    records = [{k: x[k] for k in ("date", "pv", "capturedAt")} for x in items]
    check(audit(records) == data["audit"], "Archive readings or intervals disagree")


def verify_scripts(data):
    refs = data["references"]
    start = BASE + refs["novemberLast"]["sha"] + "/"
    scripts = {}
    for path, expected in refs["scripts"]:
        time.sleep(2)
        raw = fetch(start + path)
        check(git_blob(raw) == expected, "Pinned owner script changed")
        scripts[path] = raw.decode()
    snapshot = scripts["tools/snapshot-waline-traffic.js"]
    tracker = scripts["js/waline-metrics.js"]
    chart = scripts["js/site-traffic-chart.js"]
    check(
        "timeZone: 'Asia/Shanghai'" in snapshot
        and "capturedAt: new Date().toISOString()" in snapshot,
        "Unresolved local dates or capture timestamps",
    )
    common = "const SITE_PV_PATH = '/__waline_site_pv__';"
    check(
        common in tracker
        and common in snapshot
        and "const pv = await readCounter(client, counterTable, columns, SITE_PV_PATH)" in snapshot,
        "Site counter is not linked to the snapshot script",
    )
    check(
        re.search(r"path:\s*SITE_PV_PATH,[^{}]*update:\s*true", tracker)
        and re.search(r"path:\s*SITE_UV_PATH,[^{}]*update:\s*shouldCountUv", tracker),
        "PV and UV updates differ from source assumptions",
    )
    check(
        "fetch('/data/site-traffic.json'" in chart and "Number(item.pv" in chart,
        "Archive not connected to public chart",
    )
    check("@waline/client@2.15.8/" in scripts["js/waline-esm.js"], "Unknown client version")
    time.sleep(2)
    client = fetch(
        "https://raw.githubusercontent.com/walinejs/waline/"
        + refs["clientCommit"]
        + "/packages/client/src/pageview.ts"
    ).decode()
    check(
        "if (update)" in client and "void updatePageview({" in client,
        "Review client update behavior",
    )


def inspect_html(payload):
    s = payload.decode()
    return (
        bool(re.search(r"<footer[\s>][\s\S]*?class=[\"'][^\"']*footer-inner", s)),
        len(re.findall(r"<script[^<>]*?src=[\"'][^'\"]*waline-metrics\.js[^\"']*[\"']", s, re.I)),
        bool(
            re.search(
                r'<meta[^>]*?property="og:url"[^>]*?content="https://www\.awakefantasy\.top/',
                s,
                re.I,
            )
        ),
    )


def verify_pages(data):
    refs = data["references"]
    inventories = []
    for key in ("novemberBefore", "novemberLast"):
        commit = refs[key]["sha"]
        url = f"https://api.github.com/repos/{REPO}/git/trees/{commit}?recursive=1"
        tree = json.loads(fetch(url))
        check(tree.get("truncated") is False, "Incomplete published source tree")
        inventories.append(
            sorted([[r["path"], r["sha"]] for r in tree["tree"] if r["path"].endswith(".html")])
        )
        time.sleep(2)
    check(
        inventories[0] == inventories[1] and digest(inventories[1]) == data["htmlInventorySha256"],
        "November HTML inventory changed",
    )
    for path, object_id in inventories[1]:
        payload = fetch(BASE + refs["novemberLast"]["sha"] + "/" + quote(path))
        check(
            git_blob(payload) == object_id and inspect_html(payload) == (True, 1, True),
            "Unknown footer, hostname or counter inclusion",
        )
        time.sleep(2)
    print("Both repository trees and all", len(inventories[1]), "HTML files checked")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--download", action="store_true", help="Verify the 195 inputs and counting code"
    )
    p.add_argument("--pages", action="store_true", help="Read 2 trees and 45 archived HTML files")
    p.add_argument(
        "--forecast", type=float, help="Show the November error range for a fixed PV forecast"
    )
    args = p.parse_args()
    data = verify_offline()
    for month, item in data["audit"]["bounds"].items():
        print(month, item["lower"], item["upper"])
    if args.forecast is not None:
        x = data["audit"]["bounds"]["2026-11"]
        best, worst = error_range(args.forecast, x["lower"], x["upper"])
        print(f"November error factor could range from {best:.4f} to {worst:.4f}")
    if args.download:
        verify_records(fetch(data["source"]), data)
        verify_scripts(data)
        print("Public Waline archive, capture clock and counter scripts verified")
    if args.pages:
        verify_pages(data)
