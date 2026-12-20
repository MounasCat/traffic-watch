"""Rebuild small, label-free feature snapshots from pinned public files."""

import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from .io import staged_file, write_json

ROOT = Path(__file__).resolve().parents[1]
STUDIES = ROOT / "data/studies"
PUBLIC = ROOT / "live/src/data"
CC = "https://data.commoncrawl.org/projects/hyperlinkgraph/cc-main-{0}/{1}/cc-main-{0}-{1}-ranks.txt.gz"
SOURCES = {
    "cn": (
        CC.format("2025-sep-oct-nov", "host"),
        50_000_000,
        "3e930ca6069a4509764eb0fcad63e566a4cd2a948283cb4a6f9296f9eccc8e3c",
    ),
    "us": (
        CC.format("2026-aug-sep-oct", "domain"),
        2_000_000,
        "1f0a942c4947935a2925d155e71903e5a663e1de390108fb941b5ef913741851",
    ),
    "maps": (
        "https://api.gsa.gov/technology/site-scanning/data/archive/csv/site-scanning-2026-11-30.csv",
        42_627_551,
        "8ae4ddcce82dc9a59ec0f133744885cbe39b919be450f814fe13ccfa51657f51",
    ),
    "search": (
        "https://dumps.wikimedia.org/other/clickstream/2026-11/clickstream-enwiki-2026-11.tsv.gz",
        440_880_628,
        "d1b42e0f323e8663725fd3f64a824cb3769af66138dcec31702a1245e36cdbad",
    ),
}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def populations():
    china = [r for r in load(ROOT / "data/china/reports.json") if r["year"] == 2025]
    us = load(PUBLIC / "pv-cohort.json")
    if (us["start"], us["end"], us["listId"]) != ("2026-11-11", "2026-12-10", "8PNVV"):
        raise ValueError("Choose matching historical snapshots before updating the study")
    return sorted(china, key=lambda r: r["host"]), us


def graph(rows, domains, *, hosts):
    result = {}
    for line in rows:
        fields = line.rstrip(b"\n").split(b"\t")
        host = b".".join(reversed(fields[4].split(b"."))).decode("ascii")
        if host not in domains:
            continue
        if host in result:
            raise ValueError("Duplicate graph record")
        ranks = dict(harmonic=int(fields[0]), pageRank=int(fields[2]))
        if not hosts:
            ranks["hosts"] = int(fields[5])
        if min(ranks.values()) <= 0:
            raise ValueError("Non-positive rank or size")
        result[host] = ranks
    return result


def prefix(stream, label, *, government_only=True):
    # SHA-256 covers the decompressed header and N complete rows including newlines.
    _, n, expected = SOURCES[label]
    digest = hashlib.sha256()
    head = stream.readline()
    if not head.startswith(b"#harmonicc_pos\t"):
        raise ValueError("Unexpected graph header")
    digest.update(head)
    marker = b"\tcn.gov." if label == "cn" else b"\tgov."
    for _ in range(n):
        raw = stream.readline()
        if not raw:
            raise ValueError("Incomplete graph")
        digest.update(raw)
        if not government_only or marker in raw:
            yield raw
    if digest.hexdigest() != expected:
        raise ValueError("Changed graph snapshot")


def sitemaps(rows, roots):
    # Never use GSA's DAP measurements or select a site solely via DAP.
    maps = defaultdict(dict)
    for r in rows:
        domain = r["initial_base_domain"]
        if domain not in roots or r["base_domain"] != domain:
            continue
        if not (
            set(json.loads(r["source_list"]))
            & {"pulse", "omb_idea", "other", "dod_public", "dod_2025"}
        ):
            continue
        if (
            r["live"],
            r["filter"],
            r["redirect"],
            r["sitemap_xml_scan_status"],
            r["sitemap_xml_detected"],
            r["sitemap_xml_status_code"],
        ) != ("true", "false", "false", "completed", "true", "200"):
            continue
        url = r["sitemap_xml_url"]
        parsed = urlsplit(url)
        host = parsed.hostname or ""
        count = r["sitemap_xml_count"]
        if (
            parsed.scheme not in ("http", "https")
            or not (host == domain or host.endswith("." + domain))
            or not count.isdigit()
            or int(count) <= 0
        ):
            continue
        if r["scan_date"][:10] != "2026-11-27":
            raise ValueError("Wrong scan date")
        # A mirrored sitemap must not count once per hostname.
        key = r["sitemap_xml_page_hash"] or url
        maps[domain][key] = max(maps[domain].get(key, 0), int(count))
    return {d: dict(entries=sum(m.values()), maps=len(m)) for d, m in maps.items()}


def unique_topics(mapping, roots):
    counts = Counter(t for choices in mapping.values() for t in choices)
    matches = {}
    for d, choices in mapping.items():
        if (
            d not in roots
            or len(choices) != 1
            or d in {"time.gov", "defense.gov", "clintonlibrary.gov"}
        ):
            continue
        title, (item, url) = next(iter(choices.items()))
        if counts[title] != 1:
            continue
        parsed = urlsplit(url)
        if (
            (parsed.hostname or "").removeprefix("www.") != d
            or parsed.path not in ("", "/")
            or parsed.scheme not in ("http", "https")
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Invalid official website")
        matches[title] = (d, item)
    return matches


def search_referrals(lines, topics):
    result = {}
    for line in lines:
        if not line.startswith(b"other-search\t"):
            continue
        _, title, kind, n = line.decode().strip().split("\t")
        if title not in topics:
            continue
        domain, item = topics[title]
        if kind != "external" or domain in result or int(n) <= 0:
            raise ValueError("Invalid search row")
        result[domain] = dict(search=int(n), title=title, item=item)
    return result


def assemble(cn, us, hosts, domains, maps, search):
    return {
        "cn": {r["host"]: hosts.get(r["host"].removeprefix("www."), {}) for r in cn},
        "us": {
            d: {**domains.get(d, {}), **maps.get(d, {}), **search.get(d, {})}
            for d in sorted(us["rows"])
        },
    }


def fetch(key):
    return urlopen(
        Request(SOURCES[key][0], headers={"User-Agent": "TrafficWatch-research/1.0"}), timeout=120
    )


def verified_file(label, folder):
    path = folder / label
    _, size, digest = SOURCES[label]
    if not path.exists():
        with fetch(label) as src, staged_file(path) as temp, temp.open("wb") as dst:
            while block := src.read(1024 * 1024):
                if dst.tell() + len(block) > size:
                    raise ValueError("Oversize input")
                dst.write(block)
            dst.flush()
            with temp.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                    raise ValueError("Unverified download")
    with path.open("rb") as f:
        if path.stat().st_size != size or hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError(f"Wrong input file {path}")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="Download directory for GSA and Wikimedia")
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    cn, us = populations()
    roots = set(us["rows"])
    names = {r["host"].removeprefix("www.") for r in cn}
    with fetch("cn") as response, gzip.GzipFile(fileobj=response) as f:
        hosts = graph(prefix(f, "cn"), names, hosts=True)
    with fetch("us") as response, gzip.GzipFile(fileobj=response) as f:
        domains = graph(prefix(f, "us"), roots, hosts=False)
    with verified_file("maps", args.cache).open(encoding="utf-8-sig", newline="") as f:
        maps = sitemaps(csv.DictReader(f), roots)
    topics = unique_topics(load(STUDIES / "topics.json"), roots)
    with gzip.open(verified_file("search", args.cache), "rb") as f:
        search = search_referrals(f, topics)
    if len(hosts) < 200 or len(domains) < 300 or len(maps) < 90 or len(search) < 150:
        raise ValueError("Incomplete join on pinned snapshot")
    write_json(STUDIES / "features.json", assemble(cn, us, hosts, domains, maps, search))


if __name__ == "__main__":
    main()
