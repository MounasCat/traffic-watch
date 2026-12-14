"""Join dated Tranco and CrUX snapshots without imputing unranked sites."""

import argparse
import calendar
import csv
import gzip
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

from .domain_study import CRUX, download
from .io import write_json


def end_date(i):
    return f"2025-{i:02}-{calendar.monthrange(2025, i)[1]}"


def retrieve(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for i in range(1, 13):
        date = end_date(i)
        meta = download(
            directory / f"tranco{i}.json", "https://tranco-list.eu/api/lists/date/" + date
        )
        entry = json.loads(meta.read_text())
        key = entry["list_id"]
        if not re.fullmatch("[a-zA-Z0-9]+", key) or entry["configuration"]["endDate"] != date:
            raise ValueError(f"Unexpected list for {date}")
        download(directory / f"{key}.csv", f"https://tranco-list.eu/download/{key}/1000000")
        download(directory / f"crux{i}.gz", CRUX.format(f"2025{i:02}"))


def build(directory, destination):
    months = []
    for i in range(1, 13):
        f = directory / f"tranco{i}.json"
        entry = json.loads(f.read_text())
        months.append((entry["configuration"]["endDate"], entry["list_id"]))
    months.sort()
    if [d for d, _ in months] != [end_date(i) for i in range(1, 13)]:
        raise ValueError("Expected one dated snapshot per month in 2025")
    rows = defaultdict(lambda: [[None] * 12, [None] * 12])
    for idx, (_date, key) in enumerate(months):
        with (directory / f"{key}.csv").open() as f:
            for line in f:
                if line.strip().endswith(".gov.cn"):
                    rank, host = line.strip().split(",")
                    rows[host][0][idx] = int(rank)
            if not line.startswith("1000000,"):
                raise ValueError(key)
        filename = f"crux{idx + 1}.gz"
        with gzip.open(directory / filename, "rt") as f:
            for line in f:
                if ".gov.cn," not in line:
                    continue
                origin, rank = next(csv.reader([line]))
                root = ".".join(urlsplit(origin).hostname.split(".")[-3:])
                rows[root][1][idx] = min(rows[root][1][idx] or 1000001, int(rank))
    write_json(destination, {"months": months, "ranks": rows})
    print(len(rows), "roots")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("--fetch", action="store_true")
    args = p.parse_args()
    if args.fetch:
        retrieve(args.directory)
    build(args.directory, args.destination)
