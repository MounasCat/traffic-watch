"""Build a reproducible panel of daily Wikimedia user pageviews."""

import argparse
import gzip
import json
import re
import time
from collections import Counter
from datetime import date
from hashlib import sha256
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .io import json_bytes, staged_file, write_json

START = date(2024, 1, 1)
END = date(2026, 12, 10)
MATRIX = "https://www.mediawiki.org/w/api.php?action=sitematrix&format=json"
API = "https://wikimedia.org/api/rest_v1/metrics/pageviews/aggregate"
FAMILIES = (
    "wikipedia",
    "wiktionary",
    "wikibooks",
    "wikiquote",
    "wikisource",
    "wikivoyage",
    "wikiversity",
)
HOST = re.compile(r"[a-z0-9-]+\.(" + "|".join(FAMILIES) + r")\.org")
AGENT = "TrafficWatch (data validation; https://github.com/MounasCat/traffic-watch)"


def projects(matrix):
    return sorted(
        {
            host
            for lang in matrix["sitematrix"].values()
            if isinstance(lang, dict)
            for site in lang["site"]
            if not {"closed", "private", "fishbowl"}.intersection(site)
            if HOST.fullmatch(host := site["url"].removeprefix("https://"))
        }
    )


def endpoint(host):
    if not HOST.fullmatch(host):
        raise ValueError("Unknown Wikimedia host")
    return f"{API}/{host}/all-access/user/daily/{START:%Y%m%d}00/{END:%Y%m%d}00"


def observations(host, data):
    values = [None] * ((END - START).days + 1)
    for row in data["items"]:
        if (row["project"], row["agent"], row["access"], row["granularity"]) != (
            host.removesuffix(".org"),
            "user",
            "all-access",
            "daily",
        ):
            raise ValueError("Unexpected pageview scope")
        stamp = row["timestamp"]
        if not re.fullmatch(r"\d{8}00", stamp):
            raise ValueError("Unexpected timestamp")
        idx = (date.fromisoformat(stamp[:8]) - START).days
        views = row["views"]
        if not 0 <= idx < len(values) or values[idx] is not None:
            raise ValueError("Duplicate or out-of-range day")
        if type(views) is not int or views < 0:
            raise ValueError("Invalid pageview count")
        values[idx] = views
    return values


def fetch(path, url):
    if path.exists():
        return path.read_bytes()
    for attempt in range(4):
        time.sleep(0.25)
        try:
            with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=25) as response:
                data = response.read()
            json.loads(data)
            with staged_file(path) as temp:
                temp.write_bytes(data)
            return data
        except HTTPError as exc:
            if exc.code == 404:
                return None
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 3:
                raise
            wait = exc.headers.get("Retry-After", "")
            time.sleep(int(wait) if wait.isdigit() else 5 * 2**attempt)
        except (URLError, TimeoutError):
            if attempt == 3:
                raise
            time.sleep(2**attempt)
    raise RuntimeError("Source unavailable")


def build(cache, output):
    directory = cache / f"{START}_{END}"
    matrix = fetch(directory / "sitematrix.json", MATRIX)
    hosts = projects(json.loads(matrix))
    rows, digests, missing = {}, {}, []
    for index, host in enumerate(hosts):
        data = fetch(directory / (host + ".json"), endpoint(host))
        if data is None:
            missing.append(host)
            continue
        values = observations(host, json.loads(data))
        if all(v is None for v in values):
            missing.append(host)
            continue
        rows[host] = values
        digests[host] = sha256(data).hexdigest()
        if index % 50 == 0:
            print(index + 1, "/", len(hosts), host, flush=True)
    if len(rows) < 0.9 * len(hosts) or len(rows) < 600:
        raise ValueError("Incomplete Wikimedia coverage")
    payload = json_bytes({"start": str(START), "end": str(END), "rows": rows})
    summary = {
        "matrix": MATRIX,
        "matrixSHA256": sha256(matrix).hexdigest(),
        "start": str(START),
        "end": str(END),
        "series": len(rows),
        "families": dict(Counter(h.split(".")[1] for h in rows)),
        "days": sum(v is not None for row in rows.values() for v in row),
        "missing": missing,
        "panelSHA256": sha256(payload).hexdigest(),
    }
    print(summary)
    with staged_file(output / "daily.json.gz") as temp:
        temp.write_bytes(gzip.compress(payload, compresslevel=6, mtime=0))
    write_json(output / "sources.json", {**summary, "responseSHA256": digests})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.cache, args.output)
