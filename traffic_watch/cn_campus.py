"""Audit curated university disclosures. Units stay verbatim, separate from PV labels."""

import argparse
import hashlib
import json
import re
import subprocess
import time
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .cn_reports import cache_path, document
from .io import staged_file

MANIFEST = Path("live/src/data/cn-campus.json")


def validate(rows):
    seen = set()
    for r in rows:
        key = r["host"], r["year"]
        source = urlsplit(r["url"])
        domain = ".".join(r["host"].split(".")[-3:])
        if (
            key in seen
            or not re.fullmatch(r"[a-z0-9-]+\.edu\.cn", domain)
            or not re.fullmatch(r"[a-z0-9.-]+\.edu\.cn", source.netloc)
            or source.scheme != "https"
            or not source.netloc.endswith("." + domain)
            or not re.fullmatch(r"[a-f0-9]{64}", r["sha256"])
            or "pv" in r
            or str(r["year"]) not in r["period"]
            or not re.fullmatch(
                r"(?:超过|近)?[0-9.万余]+人?次|近[0-9]+万"
                if r.get("joint")
                else r"[0-9.万余]+人?次",
                r["value"],
            )
            or (r.get("joint") and "合计" not in r["scope"])
            or r["value"] not in r["quote"].replace(",", "")
            or (r["page"] is not None and r["page"] < 1)
        ):
            raise ValueError(f"Check campus disclosure {key}")
        seen.add(key)


def text_at(path, page):
    if page is not None:
        pdf = subprocess.run(
            ["pdftotext", "-f", str(page), "-l", str(page), str(path), "-"],
            capture_output=True,
            timeout=15,
            check=True,
        )
        text = pdf.stdout.decode()
    else:
        text = "".join(
            document(path.read_bytes()).xpath(
                "//body//text()[not(parent::script or parent::style)]"
            )
        )
    return re.sub(r"\s", "", unicodedata.normalize("NFKC", text))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Source moved. Check new publication before changing the citation.")


def audit(rows, cache, fetch=False):
    validate(rows)
    opener = build_opener(NoRedirect())
    for row in rows:
        url = row["url"]
        path = cache_path(cache, url)
        if fetch and not path.exists():
            time.sleep(1)
            req = Request(
                url, headers={"User-Agent": "TrafficWatch academic website annual report research"}
            )
            with opener.open(req, timeout=20) as source:
                raw = source.read(6000001)
            if len(raw) > 6000000:
                raise ValueError(f"Oversized document: {url}")
            with staged_file(path) as tmp:
                tmp.write_bytes(raw)
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError(f"Source has changed, review manually: {url}")
        if row["quote"] not in text_at(path, row["page"]):
            raise ValueError(f"Cannot confirm value and unit: {url}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    rows = json.loads(MANIFEST.read_text())
    audit(rows, args.cache, args.fetch)
    print("Verified", len(rows), "school reports")
