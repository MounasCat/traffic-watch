"""Audit the curated Chinese annual supplement. Never admit a new record here."""

import argparse
import hashlib
import json
import re
import subprocess
import unicodedata
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from .cn_reports import cache_path, fetch, government, separate_registration, text_of
from .cn_sectors import category, validate

DATA = Path(__file__).resolve().parents[1] / "live" / "src" / "data"


def read(name):
    return json.loads((DATA / f"cn-{name}.json").read_text(encoding="utf-8"))


def historical():
    for host, items in read("portals").items():
        for year, _, _, _, _, site, *_ in items:
            yield site, host.removeprefix("www."), year
    for name in ("verification", "supplement", "additional"):
        for row in read(name):
            yield row["site"], row["host"].removeprefix("www."), row["year"]


def check_records(rows):
    """Static checks run offline and guard both directions of the identity map."""
    validate(rows)
    known = list(historical())
    sources = set()
    for row in rows:
        key = row["host"].removeprefix("www.")
        site, year, url = row["site"], row["year"], row["url"]
        if (
            not government(url)
            or not urlsplit(url).path.lower().endswith(".pdf")
            or urlsplit(url).query
            or urlsplit(url).fragment
            or url in sources
            or year != 2025
            or not re.fullmatch("[0-9a-f]{64}", row["sha256"])
            or row["review"] not in {"dual", "sponsor", "layout", "visual"}
            or row["page"] not in ({1, 2} if row["review"] == "visual" else {1})
            or row["sector"] != category(row)
            or not all(type(row[k]) is int for k in ("year", "uv", "pv", "page"))
            or (row["posts"] is not None and (type(row["posts"]) is not int or row["posts"] < 0))
        ):
            raise ValueError(f"Invalid metadata for {key}")
        if (row["review"] == "sponsor") != (
            row.get("declaredKind") == "portal" and row["kind"] == "department"
        ):
            raise ValueError(f"Missing sponsor review for {key}")
        if any(
            (site == old_site or key == old_host)
            and (site != old_site or key != old_host or year == old_year)
            for old_site, old_host, old_year in known
        ):
            raise ValueError(f"Duplicate or changed identity for {key}")
        known.append((site, key, year))
        sources.add(url)


def matches(text, row):
    """Check the form fields in context. Loose digit searches can match article views."""
    text = separate_registration(unicodedata.normalize("NFKC", text))
    text = re.sub(r"\s", "", text)
    if text.count("独立用户访问") != 1:
        return False
    header, totals = text.split("独立用户访问")
    totals = re.sub(r"\(单位:[个次条]\)|,", "", totals[:170])
    year = re.findall(r"(20\d\d)年度", header.split("网站名称")[0])
    fields = (
        r"网站名称:?"
        + re.escape(row["name"])
        + r"首页网址:?(?:https?://)?"
        + re.escape(row["host"])
        + r"\.?(?:/(?:index\.s?html?)?)?主办单位"
    )
    counts = rf"总量?{row['uv']}量?网站总访问量?{row['pv']}量?(?=信息发布|总数)"
    if row["posts"] is not None:
        counts += rf"(?:信息发布)?总数{row['posts']}(?!\d)"
    return bool(
        set(year) == {str(row["year"])}
        and re.search(fields, header, re.I)
        and re.search(rf"网站标识码:?{row['site']}(?!\d)", header)
        and re.match(counts, totals)
    )


def verify_pdf(path, row):
    raw = path.read_bytes()
    if not raw.startswith(b"%PDF") or hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("Missing PDF or changed bytes")
    if row["review"] == "visual":
        # Hand transcriptions retain a page reference. A digest proves which
        # attachment was read, not that its image was transcribed correctly.
        return "visual"
    if not matches(text_of(path), row):
        raw_order = subprocess.run(
            ["pdftotext", "-raw", "-f", "1", "-l", "1", str(path), "-"],
            timeout=10,
            check=True,
            capture_output=True,
        )
        if not matches(raw_order.stdout.decode(), row):
            raise ValueError("Unmatched name, host, ID, year or count")
    return "text"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Verify every local PDF with Poppler installed")
    parser.add_argument(
        "--download", action="store_true", help="Fetch missing files from official sites"
    )
    args = parser.parse_args()
    rows = read("reviewed")
    check_records(rows)
    print(len(rows), "annual reports", dict(Counter(r["review"] for r in rows)))
    if args.download and not args.cache:
        parser.error("--download requires --cache")
    if args.cache:
        if args.download:
            fetch(args.cache, [r["url"] for r in rows])
        verified = Counter()
        failures = []
        for row in rows:
            try:
                verified[verify_pdf(cache_path(args.cache, row["url"]), row)] += 1
            except (ValueError, OSError, subprocess.SubprocessError) as exc:
                failures.append(f"{row['host']}: {exc}")
        print("Verified source files", dict(verified))
        if failures:
            raise SystemExit("\n".join(failures))


if __name__ == "__main__":
    main()
