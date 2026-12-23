"""Validate two official Chinese-language portals without imputing month or host scope."""

import argparse
import calendar
import csv
import hashlib
import io
import json
import re
from collections import Counter
from pathlib import Path

from .cn_verified import point_metrics
from .io import write_json
from .signal_sources import PUBLIC, load

OUTPUT = PUBLIC / "portal-months.json"

SOURCE = "https://www.gov.hk/datagovhk/govhk-utilisation/govhk_utilisation.json"
TITLE = "GovHK usage statistics"
CATALOG = "https://data.gov.hk/en-data/dataset/hk-dpo-govhkstats-govhk-utilisation"
DICTIONARY = (
    "https://www.gov.hk/datagovhk/govhk-utilisation/GovHK_usage_statistics_data_spec-en.pdf"
)
TERMS = "https://data.gov.hk/en/terms-and-conditions"
CREDIT = (
    "GovHK usage statistics. © The Government of the Hong Kong Special "
    "Administrative Region and the Digital Policy Office, via DATA.GOV.HK. "
    "The data remains subject to the original Terms of Use."
)
EXPECTED = "a575d86bf8a7d8247b9d043c4e1a23d38b6eb4434f3df9a9bfd104f6c2cd470b"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def parse_govhk(data):
    if not isinstance(data, list) or len(data) != 131:
        raise ValueError("Unexpected number of source rows")
    aggregated = {}
    redundant = Counter()
    for row in data:
        if set(row) != {"As_of", "Visits", "Pageviews"}:
            raise ValueError("A source column changed")
        if any(type(row[k]) is not int or not 0 < row[k] < 2**53 for k in ("Visits", "Pageviews")):
            raise ValueError("Invalid monthly count")
        match = re.fullmatch(r"([A-Z][a-z]{2})\.([0-9]{2})", row["As_of"])
        if not match:
            raise ValueError("Unexpected date representation")
        month, year = match.groups()
        date = f"20{year}-{MONTHS.index(month) + 1:02}"
        if date in aggregated:
            if aggregated[date] != row:
                raise ValueError("Conflicting duplicate month")
            redundant[date] += 1
        aggregated[date] = row
    if redundant != {"2019-11": 1, "2019-12": 1}:
        raise ValueError("Unexpected duplicate pattern")
    expected_dates = [f"{2016 + i // 12}-{i % 12 + 1:02}" for i in range(129)]
    if list(aggregated) != expected_dates:
        raise ValueError("Missing, extra or out-of-order month")
    return {month: row["Pageviews"] for month, row in aggregated.items()}


def govhk(raw):
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED:
        raise ValueError("GovHK changed. Review the new publication before updating the snapshot.")
    return {
        "host": "www.gov.hk",
        "name": TITLE,
        "scope": "GovHK portal (Hong Kong), not all gov.hk websites",
        "source": "DATA.GOV.HK",
        "url": SOURCE,
        "catalog": CATALOG,
        "definition": DICTIONARY,
        "attribution": CREDIT,
        "terms": TERMS,
        "timeZone": None,
        "retrieved": "2026-12-23",
        "sha256": digest,
        "months": parse_govhk(json.loads(raw.decode("utf-8-sig"))),
    }


MOI = {
    "host": "www.moi.gov.tw",
    "name": "內政部全球資訊網瀏覽次數統計",
    "scope": "Taiwan Ministry of the Interior portal, publisher-defined scope",
    "metric": "瀏覽量",
    "source": "內政部資訊服務司 / 政府資料開放平臺",
    "attribution": (
        "內政部資訊服務司 [2026] [內政部全球資訊網瀏覽次數統計，2026-07-29 版] "
        "此開放資料依政府資料開放授權條款 (Open Government Data License) 進行公眾釋出，"
        "使用者於遵守本條款各項規定之前提下，得利用之。政府資料開放授權條款 https://data.gov.tw/license"
    ),
    "terms": "https://data.gov.tw/license",
    "catalog": "https://data.gov.tw/dataset/178165",
    "metadata": "https://data.gov.tw/api/v2/rest/dataset/178165",
    "url": (
        "https://opdadm.moi.gov.tw/api/v1/no-auth/resource/api/dataset/"
        "2DC9E619-55CB-449B-BE12-FF1B2399BC2F/resource/6E665B68-AD34-4098-ABF4-1D9F66107135/download"
    ),
    "retrieved": "2026-12-23",
    "timeZone": None,
    "sha256": "3769bbd31b43f6f85ef78e2a21c271c06a5a0b302236bb2ae1c56d2451fffb4e",
}


def moi(source):
    table = list(csv.reader(io.StringIO(source.decode("utf-8-sig"))))
    if len(table) != 13 or table[0] != ["單位（機關）", "年度", "月份", "瀏覽量", "備註"]:
        raise ValueError("Unexpected MOI data schema")
    result = {}
    for i, (unit, year, month, value, note) in enumerate(table[1:], start=1):
        if (unit, year, month, note) != ("內政部", "114", str(i), ""):
            raise ValueError("Invalid or annotated MOI monthly row")
        if not re.fullmatch(r"[1-9]\d{0,2}(?:,\d{3})+", value):
            raise ValueError("Not a positive count")
        # The published schema specifies ROC years (YYYROC), e.g. 114 = 2025.
        result[f"{int(year) + 1911}-{i:02}"] = int(value.replace(",", ""))
    return result


def replay(months: dict) -> dict:
    """Compare a one-month lag with a day-count adjustment on consecutive months."""
    rows = []
    for key, value in sorted(months.items()):
        y, m = map(int, key.split("-"))
        py, pm = (y, m - 1) if m > 1 else (y - 1, 12)
        prev = f"{py}-{pm:02}"
        if prev not in months:
            continue
        adjusted = months[prev] * calendar.monthrange(y, m)[1] / calendar.monthrange(py, pm)[1]
        rows.append(
            dict(host="portal", month=key, actual=value, lag=months[prev], adjusted=round(adjusted))
        )
    return {field: point_metrics(rows, field) for field in ("lag", "adjusted")}


def build(cache):
    hk = govhk((cache / "govhk_utilisation.json").read_bytes())
    raw = (cache / "moi.csv").read_bytes()
    if hashlib.sha256(raw).hexdigest() != MOI["sha256"]:
        raise ValueError("Review the new MOI file before updating the snapshot")
    tw = MOI | {"months": moi(raw)}
    return {hk["host"]: hk | dict(provider="GovHK"), tw["host"]: tw | dict(provider="MOI")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Official govhk_utilisation.json and moi.csv")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.write and not args.cache:
        parser.error("--write needs the original public files in --cache")
    data = load(OUTPUT) if not args.cache else build(args.cache)
    if args.write:
        write_json(OUTPUT, data)
    elif data != load(OUTPUT):
        parser.error("Changed portal snapshot")
    for host, series in data.items():
        print(host, len(series["months"]), replay(series["months"]))
