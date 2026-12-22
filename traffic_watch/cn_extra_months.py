"""Verify five additional public counter months without changing the V26 holdout."""

import argparse
import json
import re
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from lxml import html

from .cn_external import read_source
from .cn_months import TZ, period, previous_case, verify_raw
from .io import write_json
from .signal_sources import PUBLIC, STUDIES, load

INPUT = STUDIES / "cn-extra-months.json"
OUTPUT = PUBLIC / "cn-extra-months.json"

# The provider, public scope and ownership evidence differ for each publisher.
PROFILES = {
    "bnbutech.cn": (
        "handbook",
        "https://cloud.umami.is/analytics/eu",
        "校园手册独立项目 · 源码绑定",
        "未能访问首页，按同一版本的域名声明、统计配置和公开链接核对。不能代表学校官网。",
    ),
    "vinci.sdut.edu.cn": (
        "club",
        "https://umami.tungchiahui.cn",
        "Vinci 机器人队分站",
        "只覆盖机器人队分站，不能代表学校官网。",
    ),
    "www.moecard.app": (
        "product",
        "https://cloud.umami.is/analytics/us",
        "商业产品网站（不含应用） · 境内归属未核实",
        "只统计产品网站的网页浏览量，不含应用内使用量。",
    ),
}


def pinned_sources(refs, repository, paths):
    root = "https://raw.githubusercontent.com/" + repository + "/"
    if len(refs) != len(paths):
        raise ValueError("Missing owner source")
    revision = refs[0]["url"].removeprefix(root).split("/")[0]
    if not re.fullmatch(r"[a-f0-9]{40}", revision) or [r["url"] for r in refs] != [
        root + revision + "/" + path for path in paths
    ]:
        raise ValueError("Expected public sources pinned at one revision")


def validate_source(host, site, cache):
    group, base, *_ = PROFILES[host]
    binding = site["binding"]
    tracker = site["tracker"]
    provider = urlsplit(base).netloc
    if (
        site["group"] != group
        or not site["title"].strip()
        or list(site["source"]) != [host]
        or binding["domain"] != host
        or not re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", tracker)
        or binding["websiteUrl"] != base + "/api/websites/" + tracker
        or not re.fullmatch(
            rf"https://{re.escape(provider)}/share/[A-Za-z0-9_-]+(?:/{re.escape(host)})?",
            site["share"],
        )
    ):
        raise ValueError("Invalid provider, tracker or domain binding")
    refs = site["source"][host]
    if group == "handbook":
        # The published website was unreachable. Keep this distinct from a live
        # homepage match, including in the disclosure shown to the reader.
        pinned_sources(
            refs,
            "TurboHK/BNBUHandbook",
            ["docs/public/CNAME", "docs/.vitepress/config.mjs", "docs/zh-cn/index.md"],
        )
        cname, config, index = [read_source(ref, cache) for ref in refs]
        if cache is not None and (
            cname.decode().strip() != host
            or b"https://cloud.umami.is/script.js" not in config
            or not re.search(
                r'"data-website-id"\s*:\s*"' + re.escape(tracker) + '"', config.decode()
            )
            or ("link: " + site["share"]).encode() not in index
        ):
            raise ValueError("Unmatched project ownership evidence")
        return

    if len(refs) != (2 if group == "club" else 1) or refs[0]["url"] != f"https://{host}/":
        raise ValueError("Unexpected homepage or references")
    if group == "club":
        pinned_sources(refs[1:], "SDUTVINCI/sdutvinci_web", ["app/pages/contact/index.vue"])
    raw = [read_source(ref, cache) for ref in refs]
    if cache is not None:
        home = html.fromstring(raw[0], parser=html.HTMLParser(no_network=True))
        scripts = home.xpath("//script[@data-website-id=$tracker]/@src", tracker=tracker)
        if f"https://{provider}/script.js" not in scripts or site["share"].encode() not in raw[-1]:
            raise ValueError("Unmatched homepage tracker or public share")


def check_month(host, site, month, row, cache):
    start, n = period(month)
    if list(row["hosts"]) != [host]:
        raise ValueError("Extra host in monthly observation")
    part = row["hosts"][host]
    days = part["days"]
    if (
        len(days) != n
        or any(type(v) is not int or v <= 0 for v in days)
        or any(type(v) is not int or v != sum(days) for v in (part["pageviews"], row["pageviews"]))
    ):
        raise ValueError("Unreconciled calendar month")

    def response(ref, route, offset, length):
        first = start + timedelta(days=offset)
        after = first + timedelta(days=length)
        params = dict(
            hostname=host,
            startAt=int(first.timestamp()) * 1000,
            endAt=int(after.timestamp()) * 1000 - 1,
        )
        if route == "pageviews":
            params.update(unit="day", timezone=TZ.key)
        expected = site["binding"]["websiteUrl"] + "/" + route + "?" + urlencode(params)
        if ref["url"] != expected:
            raise ValueError("Unmatched counter origin, filters or period")
        return read_source(ref, cache)

    stats = response(part["stats"], "stats", 0, n)
    # A slow provider may serve daily bins in smaller windows. Reconstruct each
    # request from the preceding boundary to exclude gaps and duplicated dates.
    offset = 0
    bins = []
    for segment in part["daily"]:
        length = segment["length"]
        if type(length) is not int or not 1 <= length <= n - offset:
            raise ValueError("Invalid segment length")
        raw = response(segment, "pageviews", offset, length)
        if cache is not None:
            rows = sorted(json.loads(raw)["pageviews"], key=lambda r: r["x"])
            dates = [
                (start + timedelta(days=i)).date().isoformat()
                for i in range(offset, offset + length)
            ]
            if [r["x"][:10] for r in rows] != dates:
                raise ValueError("Daily bins outside their requested segment")
            bins.extend(rows)
        offset += length
    if offset != n:
        raise ValueError("Incomplete daily series")
    if (
        cache is not None
        and verify_raw(month, json.loads(stats), {"pageviews": bins})["days"] != days
    ):
        raise ValueError("Stored days do not match public counter responses")


def validate(data, cache=None):
    sites = data["sites"]
    if data["timezone"] != TZ.key or sites.keys() != PROFILES.keys():
        raise ValueError("Unexpected time zone or publisher")
    previous = {}
    for source in ("cn-months.json", "cn-external.json"):
        previous.update(load(STUDIES / source)["sites"])
    trackers = {site["tracker"]: h for h, site in previous.items()}
    for host, site in sites.items():
        validate_source(host, site, cache)
        if trackers.setdefault(site["tracker"], host) != host:
            raise ValueError("Counter already bound to another host")
        prior = previous.get(host)
        if prior and (
            site["tracker"] != prior["tracker"]
            or site["share"] != prior["share"]
            or prior["months"].keys() & site["months"].keys()
        ):
            raise ValueError("Conflicting publisher or existing month")
        if not site["months"]:
            raise ValueError("No monthly observations")
        for month, row in site["months"].items():
            check_month(host, site, month, row, cache)
    return sites


def observations(sites):
    rows = []
    for host, site in sites.items():
        _, _, scope, scope_note = PROFILES[host]
        for month, record in sorted(site["months"].items()):
            pv = record["pageviews"]
            rows.append(
                dict(
                    host=host,
                    name=site["title"],
                    metric="月度 PV",
                    scope=scope,
                    scopeNote=scope_note,
                    period=month,
                    value=format(pv, ","),
                    url=site["share"],
                    kind="Umami 公开统计",
                    quote=f"{host} {pv:,}。北京时间逐日合计与完整自然月统计一致。",
                    hosts=[host],
                    monthlyPv=pv,
                )
            )
    return dict(rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Optional original responses named by SHA-256")
    parser.add_argument("--check", action="store_true", help="Check the published files offline")
    args = parser.parse_args()
    sites = validate(load(INPUT), args.cache)
    result = observations(sites)
    if args.check:
        if result != load(OUTPUT):
            parser.error("Published observations differ from the study")
    else:
        write_json(OUTPUT, result)
    for host, site in sites.items():
        for month in site["months"]:
            print(host, month, site["months"][month]["pageviews"])
            if prior := previous_case(host, site, month):
                print(
                    f"  Previous month {prior['baseline']} PV, weekday model {prior['estimate']} PV"
                )
