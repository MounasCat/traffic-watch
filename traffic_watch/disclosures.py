"""Audit site-specific disclosures and replay time-ordered PV/UV case studies."""

import argparse
import hashlib
import re
import time
from collections import defaultdict
from decimal import Decimal
from math import sqrt
from pathlib import Path
from statistics import median
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from lxml import html

from .cn_campus import NoRedirect, text_at
from .cn_reports import cache_path
from .io import staged_file, write_json
from .signal_sources import PUBLIC, load

MANIFEST = PUBLIC / "disclosures.json"
OUTPUT = PUBLIC / "disclosure-cases.json"
# Scope must match the original measurement, including the channel and time window.
SERIES = {
    "auto": ("autohome.com.cn", "1527636", " 年 1–9 月"),
    "video": ("v.ifeng.com", "1509646", " 年 12 月"),
}
ISSUERS = {
    "m18.com": "1501775",
    "sogua.com": "1441564",
    "autohome.com.cn": "1527636",
    "ifeng.com": "1509646",
}


def filing_month(r):
    """Read the PV row in thousands in filing order, never the adjacent UV row."""
    marker = "Number of page views of our website in the last month of each period"
    if r["host"] == "sogua.com":
        months = {"December 2005": "2005-12", "December 2007": "2007-12", "March 2008": "2008-03"}
        amounts = {
            months[k]: int(v) * 1_000_000
            for v, k in re.findall(r"(\d+) million in ((?:December|March) \d{4})", r["quote"])
        }
        return amounts.get(r["month"])
    if r["host"] != "m18.com" or "(in thousands)" not in r["quote"] or marker not in r["quote"]:
        raise ValueError("Expected a website PV table")
    header, cells = r["quote"].split(marker)
    years = re.findall(r"20[0-9]{2}", header)
    split = len(years) - 2 if "Six MonthsEnded June 30" in header else len(years)
    months = [y + ("-12" if i < split else "-06") for i, y in enumerate(years)]
    counts = [int(Decimal(v.replace(",", "")) * 1000) for v in cells.lstrip("*").split()]
    return dict(zip(months, counts, strict=True)).get(r["month"])


def validate(rows):
    seen = set()
    for r in rows:
        site = r["host"]
        source = urlsplit(r["url"])
        key = (site, r["period"], r["scope"], r["metric"])
        school = site.endswith(".edu.cn")
        root = ".".join(site.split(".")[-3:]) if school else site
        if r["kind"].startswith("SEC 文件"):
            issuer = ISSUERS.get("ifeng.com" if site.endswith(".ifeng.com") else site)
            trusted = (
                issuer
                and source.netloc == "www.sec.gov"
                and re.fullmatch(
                    rf"/Archives/edgar/data/{issuer}/[0-9]{{18}}/[a-zA-Z0-9_.-]+\.htm", source.path
                )
            )
        else:
            trusted = (
                r["kind"] == ("学校年报" if school else "网站自述")
                and (source.netloc == root or source.netloc.endswith("." + root))
                and (school or r["period"] == "未注明统计期")
            )
        if (
            key in seen
            or not trusted
            or source.scheme != "https"
            or source.fragment
            or not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", site)
            or not re.fullmatch(r"[a-z0-9.-]+", source.netloc)
            or not re.fullmatch("[a-f0-9]{64}", r["sha256"])
            or not r["quote"]
            or (r["page"] is not None and r["page"] < 1)
            or any(not r[k] for k in ("name", "scope", "period", "value", "metric"))
        ):
            raise ValueError(f"Invalid disclosure: {key}")
        if site in ("m18.com", "sogua.com"):
            pv = filing_month(r)
            if (
                not pv
                or pv != r["monthlyPv"]
                or r["metric"] != "月度 PV"
                or r["period"] != r["month"]
                or r["value"] != ("约 " if site == "sogua.com" else "") + format(pv, ",")
                or r["filingDate"][:7] <= r["month"]
            ):
                raise ValueError("Unmatched filing month or amount")
        seen.add(key)


def check_school_period(period, title, text):
    # Publication paths and upload dates can differ from the actual reporting year.
    if period.endswith(" 学年"):
        start, end = period.split()[0].split("–")
        valid = int(end) == int(start) + 1 and re.search(rf"{start}[-—~至–]{end}学年", title)
    elif period.startswith("截至 "):
        year, month, day = map(int, period.split()[1].split("-"))
        valid = f"{year}年{month}月{day}日" in text
    else:
        year, month, *days = map(int, period.split("-"))
        marker = f"{month}月" + (f"{days[0]}日" if days else "")
        valid = marker in text and re.search(rf"{year - 1}[-—~至–]{year}学年", title)
    if not valid:
        raise ValueError(f"Reporting period not supported: {period}")


def audit(rows, folder, fetch=False):
    validate(rows)
    folder.mkdir(parents=True, exist_ok=True)
    checked = {}
    for r in rows:
        url = r["url"]
        path = cache_path(folder, url)
        if not path.exists() and fetch:
            time.sleep(1)
            req = Request(
                url, headers={"User-Agent": "TrafficWatch/1.0 (public disclosures research)"}
            )
            with build_opener(NoRedirect()).open(req, timeout=30) as response:
                raw = response.read(15_000_000)
            if hashlib.sha256(raw).hexdigest() != r["sha256"]:
                raise ValueError(f"Source changed, review required: {url}")
            with staged_file(path) as tmp:
                tmp.write_bytes(raw)
        key = (url, r["page"])
        if key not in checked:
            raw = path.read_bytes()
            if r["kind"] == "学校年报":
                text = text_at(path, r["page"])
            elif r["kind"].startswith("SEC"):
                text = " ".join(html.fromstring(raw).text_content().split())
            else:
                page = raw.decode("utf8", "replace")
                if page.count("�") >= 30:
                    page = raw.decode("gb18030", "replace")
                body = html.fromstring(page).xpath(
                    "//body//text()[not(parent::script or parent::style)]"
                )
                text = re.sub(r"\s+", " ", "".join(body))
            checked[key] = (hashlib.sha256(raw).hexdigest(), text)
        digest, text = checked[key]
        if r["kind"] == "学校年报":
            title = text_at(path, 1) if r["page"] else text
            check_school_period(r["period"], title, text)
        if digest != r["sha256"] or r["quote"] not in text:
            raise ValueError(f"Review source or citation: {url}")


def paired(rows):
    points = defaultdict(dict)
    for r in rows:
        if "pair" not in r:
            continue
        domain, issuer, window = SERIES[r["pair"]]
        metric = {"日均 PV": "pv", "日均 UV": "uv"}.get(r["metric"])
        year = r["period"][:4]
        if (
            not metric
            or r["host"] != domain
            or not year.isdigit()
            or r["period"] != year + window
            or r["kind"] != "SEC 文件 · 艾瑞"
            or f"/data/{issuer}/" not in r["url"]
            or not re.fullmatch("[1-9][0-9]*万", r["value"])
        ):
            raise ValueError("Incompatible channel, unit or window")
        count = int(r["value"][:-1]) * 10000
        # Quotes retain the original numbers in millions. Match the metric as well.
        number = rf"(?<![0-9.]){count / 1e6:.1f}".replace(".", "\\.")
        phrase = "daily page views" if metric == "pv" else "daily unique visitors"
        pattern = number + r" million (?:average )?" + phrase
        if metric == "uv" and domain == "v.ifeng.com" and int(year) <= 2013:
            pattern = rf"daily unique visitors .*?to {number} million in December {year}"
        if not re.search(pattern, r["quote"]):
            raise ValueError("Paired value disagrees with filing")
        point = points[domain, int(year)]
        if metric in point or (point and (point["url"], point["scope"]) != (r["url"], r["scope"])):
            raise ValueError("Ambiguous observation")
        point.update(url=r["url"], scope=r["scope"], period=r["period"])
        point[metric] = count
    if any(set(point) != {"pv", "uv", "url", "scope", "period"} for point in points.values()):
        raise ValueError("Missing matching count")
    return points


def predict(previous_pv, previous_uv, current_uv):
    ratio = Decimal(current_uv) / Decimal(previous_uv)
    return {
        "previous": previous_pv,
        "damped": round(previous_pv * sqrt(ratio)),
        "depth": round(previous_pv * ratio),
    }


def replay(rows):
    validate(rows)
    points = paired(rows)
    cases = []
    for (host, year), now in sorted(points.items()):
        before = points.get((host, year - 1))
        if not before or before["scope"] != now["scope"]:
            continue
        estimates = predict(before["pv"], before["uv"], now["uv"])
        actual = now["pv"]
        errors = {k: max(value / actual, actual / value) for k, value in estimates.items()}
        cases.append(dict(host=host, before=before, now=now, estimates=estimates, errors=errors))
    if not cases:
        raise ValueError("No comparable adjacent periods")
    summary = {
        k: dict(
            median=median(r["errors"][k] for r in cases),
            worst=max(r["errors"][k] for r in cases),
            wins=sum(r["errors"][k] < r["errors"]["previous"] for r in cases),
        )
        for k in cases[0]["estimates"]
    }
    return dict(cases=cases, summary=summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    if args.fetch and not args.cache:
        parser.error("--fetch needs --cache")
    records = load(MANIFEST)
    if args.cache:
        audit(records, args.cache, args.fetch)
    result = replay(records)
    write_json(OUTPUT, result)
    print(len(records), result["summary"])
