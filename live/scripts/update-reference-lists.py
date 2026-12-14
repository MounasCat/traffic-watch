"""Build small, exact-match indexes from dated Majestic and CrUX public lists."""

import argparse
import base64
import csv
import gzip
import io
import json
from collections import defaultdict
from datetime import datetime
from email.utils import parsedate_to_datetime
from itertools import islice
from pathlib import Path
from urllib.request import Request, urlopen

LIMIT = 100_000
DEST = Path(__file__).resolve().parents[1] / "src/data/reference-lists.json"
MAJESTIC = "https://downloads.majestic.com/majestic_million.csv"
CRUX = "https://raw.githubusercontent.com/zakird/crux-top-lists/main/data/global/{}.csv.gz"


def bucket(key):
    value = 0
    for byte in key.encode("ascii"):
        value = (value * 31 + byte) % 256
    return value


def build(rows):
    blocks = defaultdict(list)
    for key, values in rows:
        blocks[bucket(key)].append("\t".join([key, *values]))
    if not blocks:
        raise ValueError("Empty upstream list")
    return {
        index: base64.b64encode(gzip.compress("\n".join(sorted(lines)).encode(), mtime=0)).decode()
        for index, lines in sorted(blocks.items())
    }


def request(url):
    return urlopen(
        Request(url, headers={"User-Agent": "TrafficWatch/8 (public research dashboard)"}),
        timeout=90,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("month", help="published CrUX month, YYYYMM")
    month = parser.parse_args().month
    stamp = datetime.strptime(month, "%Y%m").strftime("%Y-%m")
    with request(MAJESTIC) as response:
        date = parsedate_to_datetime(response.headers["Last-Modified"]).date().isoformat()
        rows = csv.DictReader(io.TextIOWrapper(response, encoding="utf-8"))
        subset = list(islice(rows, LIMIT))
        if len(subset) != LIMIT or int(subset[-1]["GlobalRank"]) != LIMIT:
            raise ValueError("Incomplete Majestic list")
        major = build(
            (r["Domain"].lower(), [r[k] for k in ("GlobalRank", "TldRank", "RefSubNets", "RefIPs")])
            for r in subset
        )
    with request(CRUX.format(month)) as response, gzip.open(response, "rt") as stream:
        rows = csv.DictReader(stream)
        chrome = build(
            (r["origin"], [r["rank"]])
            for r in rows
            if 0 < int(r["rank"]) <= LIMIT and r["origin"].isascii()
        )
    payload = {
        "coverage": LIMIT,
        "majestic": {"date": date, "blocks": major},
        "crux": {"date": stamp, "blocks": chrome},
    }
    temp = DEST.with_suffix(".tmp")
    temp.write_text(json.dumps(payload, separators=(",", ":")) + "\n")
    temp.replace(DEST)
    print(f"Majestic {date} and CrUX {stamp} written to {DEST.name}")


if __name__ == "__main__":
    main()
