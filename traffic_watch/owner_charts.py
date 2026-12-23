"""Check a publisher's month chart, a questionable series and five rounded images.

Default checks use only the included observations. Add --download to read the
owner charts or --images to compare the five image hashes. Use --zhheo-file for
an archived public month response if November has rolled out of the chart.
"""

import argparse
import json
import re
import time
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1] / "data/studies"
MONTHS = ROOT.parents[1] / "live/src/data/publisher-months.json"
MONTHS_SHA = "bd48fd0c03b2ea13683df75874faeff98718335e601321e16cf68f162ac760f4"
FILE_SHA = "ea5414d1fe1b70dc74edf2d06cb858065198bd22b0283e830d4bd3127cef85e7"
TARGET = "2026-11"


def check(ok, error):
    if not ok:
        raise ValueError(error)


def signature(value):
    return sha256(value).hexdigest()


def digest_row(record):
    row = {k: record[k] for k in ("host", "month", "pageviews")}
    stable = json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n"
    return signature(stable.encode())


def read_manifest():
    content = (ROOT / "owner-charts.json").read_bytes()
    check(signature(content) == FILE_SHA, "Manifest changed, review sources before accepting it")
    data = json.loads(content)
    zh, fo = data["observations"]
    (excluded,) = data["excluded"]
    for row in (zh, fo):
        check(
            row["month"] == TARGET and type(row["pageviews"]) is int and row["pageviews"] > 0,
            "Invalid monthly observation",
        )
        check(row["rowSha256"] == digest_row(row), "Observation changed")
        check(
            row["strictEligible"] is False
            and row["countingTimeZone"] is None
            and not row["verifiedAllDays"]
            and not row["verifiedSingleHostname"],
            "A publisher chart cannot establish daily or single-host coverage",
        )
    check(
        zh["status"] == "publisher-chart-only" and fo["status"] == "unresolved-coverage",
        "Review classification changed",
    )
    check(
        [d["month"] for d in excluded["charts"]] == [f"2023-{i:02}" for i in range(8, 13)]
        and all(
            re.fullmatch(r"\d+\.\d{2}k", item["displayedViews"]) and "pageviews" not in item
            for item in excluded["charts"]
        ),
        "Only approximate chart labels are expected",
    )
    return zh, fo, excluded


def following_month(day):
    return date(day.year + (day.month == 12), day.month % 12 + 1, 1)


def series(reference):
    full = MONTHS.read_bytes()
    check(signature(full) == MONTHS_SHA, "Published totals changed")
    website = json.loads(full)[reference["host"]]
    check(
        website["catalog"] == reference["page"] and website["timeZone"] is None,
        "Unexpected legend or reporting time zone",
    )
    values = website["months"]
    check(
        list(values) == [f"2026-{m:02}" for m in range(1, 12)]
        and all(type(v) is int and v > 0 for v in values.values()),
        "Invalid monthly sequence",
    )
    check(values[TARGET] == reference["pageviews"], "November total changed")
    return values


def validate_zhheo(raw, reference):
    chart = json.loads(raw)
    check(chart["period"] == chart["unit"] == "month", "Expected a natural-month chart")
    generated = datetime.fromisoformat(chart["generatedAt"])
    check(generated.tzinfo is not None, "Expected a timestamp with an offset")
    # The timestamp identifies publication time. It does not specify the
    # counting timezone used by the source analytics database.
    values = {}
    previous = None
    for item in chart["items"]:
        current = date.fromisoformat(item["date"])
        pv = item["pageviews"]
        check(
            current.day == 1 and (previous is None or following_month(previous) == current),
            "Month labels must be adjacent, sorted and start on day one",
        )
        check(
            type(pv) is int and pv >= 0 and type(item["visitors"]) is int and item["visitors"] >= 0,
            "Missing or invalid pageviews or visitors",
        )
        values[current.isoformat()[:7]] = pv
        previous = current
    check(
        len(values) == 12
        and type(chart["total"]) is int
        and sum(values.values()) == chart["total"],
        "Expected twelve monthly entries adding to chart total",
    )
    check(TARGET in values, "November is outside the rolling chart, use a dated archive")
    check(generated.date() >= date(2026, 12, 1), "Incomplete November")
    check(values[TARGET] == reference["pageviews"], "Owner chart pageviews changed")
    expected = series(reference)
    for month in values.keys() & expected.keys():
        check(values[month] == expected[month], "Released and observed totals differ")
    return values[TARGET]


def validate_fomal(raw, reference):
    obj = json.loads(raw)
    check(
        obj["source"] == "baidu-tongji" and obj["metrics"] == "pv_count",
        "Wrong published metric or sample data",
    )
    periods = obj["trends"]["months"]
    counts = obj["trends"]["values"]
    expected = [f"{y}-{m:02}" for y, m0 in ((2025, 5), (2026, 1)) for m in range(m0, 13)]
    check(
        periods == expected
        and len(counts) == len(periods)
        and all(type(v) is int and v >= 0 for v in counts),
        "Incomplete month entries",
    )
    check(counts[periods.index(TARGET)] == reference["pageviews"], "November chart changed")
    check(obj["startDate"] == "20220901" and obj["endDate"] == "20261221", "Date span changed")
    # The group sums cover a different span. Never treat these as interchangeable
    # measures or infer missing website traffic by subtracting one from another.
    check(
        sum(counts) == reference["trendTotal"]
        and sum(row["value"] for row in obj["sources"]) == reference["sourceGroupTotal"]
        and sum(row["value"] for row in obj["district"]) == reference["regionGroupTotal"],
        "Published group aggregates changed",
    )
    check(signature(raw) == reference["sourceSha256"], "Pinned source file changed")
    return counts[periods.index(TARGET)]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Source moved. Review the new publication before following it")


def download(url, referer=None):
    # All URLs are in a locked manifest. Never accept a replacement URL from
    # upstream page contents, request credentials or persist session cookies.
    check(url.startswith("https://"), "HTTPS required")
    headers = {
        "User-Agent": "TrafficWatch/1.0 (public aggregate verification; github.com/MounasCat/traffic-watch)"
    }
    if referer:
        headers["Referer"] = referer
    request = Request(url, headers=headers)
    with build_opener(NoRedirect()).open(request, timeout=30) as response:
        check(response.status == 200 and response.url == url, "Unexpected endpoint")
        content = response.read(2_000_001)
    check(len(content) <= 2_000_000, "Oversized source")
    return content


def verify_online(zh, fo):
    page = download(zh["page"]).decode()
    for phrase in (
        "站点的访问量与访客数",
        "最近 12 个月",
        "访问量 (PV)",
        "访客数 (UV)",
        'data-mode="month"',
    ):
        check(phrase in page, "Owner chart legend changed")
    time.sleep(2)
    raw = download(zh["source"], zh["page"])
    validate_zhheo(raw, zh)
    print(
        zh["host"],
        TARGET,
        "monthly pageviews verified. Same raw snapshot:",
        signature(raw) == zh["sourceSha256"],
    )
    time.sleep(2)
    validate_fomal(download(fo["source"]), fo)
    print(fo["host"], "published chart reproduced, coverage unresolved")


def verify_images(excluded):
    page = download(excluded["page"]).decode()
    check(
        "每个月博客的浏览数据" in page and "统计系统更换导致数据不全" in page,
        "Report introduction changed",
    )
    for chart in excluded["charts"]:
        check(chart["url"] in page, "Original image citation missing")
        time.sleep(2)
        data = download(chart["url"], excluded["page"])
        check(signature(data) == chart["sha256"], "Chart image changed")
        print(chart["month"], "image bytes match. Read the rounded label manually.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--download", action="store_true")
    p.add_argument("--images", action="store_true")
    p.add_argument("--zhheo-file", type=Path)
    args = p.parse_args()
    zh, fo, excluded = read_manifest()
    print("Included monthly publisher entries", len(series(zh)))
    print("One unresolved series and five rounded images excluded from PV.")
    if args.zhheo_file:
        raw = args.zhheo_file.read_bytes()
        check(signature(raw) == zh["sourceSha256"], "Expected the frozen monthly response")
        validate_zhheo(raw, zh)
        print("Archived November response verified")
    if args.download:
        verify_online(zh, fo)
    if args.images:
        verify_images(excluded)
