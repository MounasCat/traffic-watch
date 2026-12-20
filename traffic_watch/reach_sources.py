"""Join public signals at domain scope, independently of the observed PV."""

import argparse
import gzip
import re
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

from .io import staged_file, write_json
from .signal_sources import PUBLIC, SOURCES, STUDIES, fetch, load, prefix

CHROME = "https://raw.githubusercontent.com/zakird/crux-top-lists/main/data/global/{}.csv.gz"
TRANCO = "https://tranco-list.eu/download/7462X/1000000"
DIGESTS = {
    "202606": "c3eeeeda07fcde37093017a74f067d5bf2b5cf8de8a4fc6b0236eb517d65a306",
    "202607": "5a51e5dc66048ee589c6414f509fba3a347c562f6d326cc6afc5190d73be0f43",
    "202608": "4ae541994a7e28f2a9ddd33f711effde9346c4128c506782fa77c268d8f3905b",
    "202609": "be444a341be6b4b0ffb2acae08acef67c77243c01bb071a69b26f87c53011f88",
    "202610": "410165bb4a6bdb735adbb0d317280dff21ad7555ea35016d0ae8d72c5ad14911",
    "202611": "68ea8076febd92a87c13e7d9f66c00d66e35c8c8359b5ab7dfe3d56cd5f82d66",
}
LIST_HASH = "9adac297305e77f34ecd52e6bbc5f0d3dfe6ed7434c4536722f81daf6e0f9b57"
GRAPH_HASH = "c2097d8e40bf29224d44d23d1280eac2485953992d9f43a4996dfea618acff82"
INDEX = PUBLIC / "reach-index.json"


def verified(path, url, digest):
    if not path.exists():
        with urlopen(url, timeout=120) as res:
            data = res.read(32_000_000)
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected snapshot: {url}")
        with staged_file(path) as tmp:
            tmp.write_bytes(data)
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Changed snapshot: {path}")
    return path


def graph_file(folder):
    path = folder / "domain.tsv"
    if not path.exists():
        with (
            fetch("us") as response,
            gzip.GzipFile(fileobj=response) as stream,
            staged_file(path) as tmp,
            tmp.open("wb") as out,
        ):
            out.writelines(prefix(stream, "us", government_only=False))
    if sha256(path.read_bytes()).hexdigest() != GRAPH_HASH:
        raise ValueError("Unexpected Common Crawl domain graph")
    return path


def targets():
    records = load(STUDIES / "sectors.json")["fr"]["rows"]
    return (
        {d for r in records for d in r["domains"]}
        | set(load(PUBLIC / "pv-cohort.json")["rows"])
        | set(load(PUBLIC / "domestic.json")["catalog"])
        | set(load(PUBLIC / "portal-extension.json")["catalog"])
    )


def graph_subset(lines, names, ranks):
    out = {}
    for line in lines:
        a, _, b, _, key, n = line.split("\t")
        domain = ".".join(reversed(key.split(".")))
        rank = ranks.get(domain)
        if domain not in names and not domain.endswith(".cn") and (not rank or rank > 100000):
            continue
        if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", domain):
            continue
        if domain in out or min(int(a), int(b), int(n)) < 1:
            raise ValueError("Invalid graph entry")
        out[domain] = [rank, int(a), int(b), int(n)]
    return out


def chrome_rows(lines, records):
    counts = {}
    for line in lines:
        origin, bucket = line.rstrip().split(",")
        name = origin.partition("://")[2].partition(":")[0]
        while "." in name:
            if name in records:
                tier = int(bucket)
                row = counts.setdefault(name, [0, 0, tier])
                row[0] += 1
                row[1] += 1_000_000 // tier
                row[2] = min(row[2], tier)
            name = name.partition(".")[2]
    return counts


def collect(folder, extra):
    path = verified(folder / "7462X.csv", TRANCO, LIST_HASH)
    with path.open() as rows:
        ranks = {host: int(rank) for rank, host in (line.strip().split(",") for line in rows)}
    with graph_file(folder).open() as f:
        records = graph_subset(f, targets() | set(extra), ranks)
    del ranks
    for month, digest in DIGESTS.items():
        path = verified(folder / (month + ".gz"), CHROME.format(month), digest)
        with gzip.open(path, "rt") as f:
            if next(f).strip() != "origin,rank":
                raise ValueError("Invalid CrUX archive")
            origins = chrome_rows(f, records)
        for name, row in records.items():
            n, w, b = origins.get(name, (0, 0, None))
            row.append(w)
            if month == "202611":
                row.extend([n, b])
    return dict(
        graph=SOURCES["us"][0],
        graphSHA256=GRAPH_HASH,
        tranco=TRANCO,
        trancoSHA256=LIST_HASH,
        crux=CHROME,
        digests=DIGESTS,
        fields=["tranco", "harmonic", "pageRank", "hosts", *DIGESTS, "origins", "bestTier"],
        rows=dict(sorted(records.items())),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--include", nargs="*", default=[])
    parser.add_argument("--out", type=Path, default=INDEX)
    args = parser.parse_args()
    result = collect(args.folder, args.include)
    write_json(args.out, result)
    print("Matched", len(result["rows"]), "domains")
