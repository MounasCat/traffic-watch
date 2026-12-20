"""Reduce archived public signals and counter feeds without retaining full pages."""

import argparse
import gzip
import hashlib
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from lxml import etree

from .cn_directory import compile_directory
from .io import write_json
from .signal_sources import ROOT, STUDIES, graph, load, prefix

DAY = date(2026, 12, 12)
DAYS = [(DAY + timedelta(days=i)).isoformat() for i in range(5)]
FEED = "https://www.toplist.cz/stat/{}/"
LIST_ID = "7462X"
LIST_URL = f"https://tranco-list.eu/download/{LIST_ID}/1000000"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def parse_feed(raw, code):
    """Only published, complete days. Absent days and hidden counters stay missing."""
    if len(raw) > 32768 or not re.fullmatch(r"\d+", code):
        raise ValueError("Invalid counter")
    parser = etree.XMLParser(no_network=True, resolve_entities=False, load_dtd=False)
    root = etree.fromstring(raw, parser)
    base = FEED.format(code)
    if root.tag != "rss" or root.findtext("channel/link") != base:
        raise ValueError("Counter identity mismatch")
    series = {}
    for item in root.findall("channel/item"):
        key = datetime.strptime(item.findtext("title", "").strip(), "%d.%m. %Y").date().isoformat()
        match = re.fullmatch(
            r"návštěvy:\s*(\d+)\s+zhlédnutí:\s*(\d+)(?:\s+pořadí:.*)?",
            item.findtext("description", "").strip(),
        )
        if not match or key in series or key not in DAYS or item.findtext("link") != base:
            raise ValueError("Unexpected TOPlist item")
        visits, pv = map(int, match.groups())
        if not 0 <= visits <= pv:
            raise ValueError("Invalid counters")
        series[key] = [visits, pv]
    return [series.get(day) for day in DAYS]


def feed_snapshot(folder):
    data = load(STUDIES / "sectors.json")["cz"]
    rows = []
    for item in data["rows"]:
        code = item["code"]
        path = folder / code
        if not path.exists():
            continue
        meta = load(folder / (code + ".meta"))
        if meta["url"] != FEED.format(code) + "rss/":
            raise ValueError("Mismatched RSS URL")
        series = parse_feed(path.read_bytes(), code)
        rows.append(
            dict(
                code=code,
                host=item["host"],
                sector=item["sector"],
                at=meta["at"],
                sha256=digest(path),
                days=series,
            )
        )
    return dict(days=DAYS, source=FEED + "rss/", rows=rows)


def graph_scale(network, targets):
    """Crunch descendants once, separating site features from PV disclosures."""
    grouped = defaultdict(list)
    for key, v in network.items():
        name = key
        while name.endswith(".gov.cn"):
            if name in targets:
                grouped[name].append(v)
            name = name.partition(".")[2]
    return {
        k: [len(v), min(t["harmonic"] for t in v), min(t["pageRank"] for t in v)]
        for k, v in sorted(grouped.items())
    }


def archive_graph(lines):
    from itertools import tee

    # Store only the .gov.cn records of the pinned 50M row prefix.
    rows, names = tee(lines)
    hosts = {
        b".".join(reversed(line.rstrip(b"\n").split(b"\t")[4].split(b"."))).decode("ascii")
        for line in names
    }
    return graph(rows, hosts, hosts=True)


def features(folder, network):
    directory = compile_directory(folder)
    original = load(STUDIES / "directory.json")
    # No overrides to approved directory labels.
    for h in original["catalog"]:
        directory["catalog"].pop(h, None)
        directory["portals"].pop(h, None)
    directory["ranks"] = {k: network[k] for k in directory["portals"] if k in network}
    targets = {
        r["host"].removeprefix("www.")
        for r in load(ROOT / "data/china/reports.json")
        if r["year"] == 2025
    }
    french = load(STUDIES / "sectors.json")["fr"]["rows"]
    names = {r["domains"][0] for r in french if len(r["domains"]) == 1}
    source = folder / "tranco202610"
    meta = load(folder / "list202610")
    if meta["list_id"] != LIST_ID or meta["configuration"]["endDate"] != "2026-10-31":
        raise ValueError("Wrong Tranco month")
    ranks = {}
    i = 0
    with source.open() as f:
        for i, line in enumerate(f, 1):
            rank, name = line.strip().split(",")
            if int(rank) != i:
                raise ValueError("Tranco order changed")
            if name in names:
                ranks[name] = i
    if i != 1000000:
        raise ValueError("Incomplete ranking")
    return dict(
        directory=directory,
        scale=graph_scale(network, targets),
        france=dict(url=LIST_URL, sha256=digest(source), ranks=ranks),
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("graph", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    with gzip.open(args.graph, "rb") as f:
        network = archive_graph(prefix(f, "cn"))
    write_json(args.output / "precision-inputs.json", features(args.archive, network))
    write_json(args.output / "counter-days.json", feed_snapshot(args.archive / "feeds"))


if __name__ == "__main__":
    main()
