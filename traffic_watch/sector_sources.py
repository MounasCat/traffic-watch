"""Extract only published visit and pageview totals, keeping time and scope explicit."""

import argparse
import csv
import gzip
import hashlib
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from lxml import html

from .io import write_json
from .signal_sources import STUDIES, fetch, graph, load, prefix

ACPM = "https://www.acpm.fr"
RANKING = ACPM + "/classements/united-web-sites-"
TOP = "https://www.toplist.cz/"
CRUX_HASH = "68ea8076febd92a87c13e7d9f66c00d66e35c8c8359b5ab7dfe3d56cd5f82d66"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def page(path):
    return html.fromstring(
        path.read_bytes(), parser=html.HTMLParser(encoding="utf-8", no_network=True)
    )


def words(node):
    return " ".join(node.text_content().split())


def domain(value):
    host = value.encode("idna").decode("ascii").lower().removeprefix("www.").rstrip(".")
    if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}", host):
        raise ValueError(f"Unexpected domain {host!r}")
    return host


def acpm_rows(doc):
    if "NOVEMBRE 2026" not in words(doc.xpath("//h1")[0]).upper():
        raise ValueError("Wrong ACPM reporting month")
    header = [words(c) for c in doc.xpath("//tr[th]")[0].xpath("./th")]
    if header[3] != "Visites Totales" or header[7] != "Pages Vues Totales":
        raise ValueError("Unexpected ACPM metric columns")
    for row in doc.xpath("//tr[td]"):
        cells = row.xpath("./td")
        views = words(cells[7]).replace(" ", "")
        visits = words(cells[3]).replace(" ", "")
        if views == visits == "-":
            continue
        if not views.isdecimal() or not visits.isdecimal() or not 0 < int(visits) <= int(views):
            raise ValueError("Missing or invalid ACPM totals")
        link = cells[2].xpath("./a/@href")[0]
        if not re.fullmatch(r"/les-membres/support/[0-9-]+/[a-z0-9-]+", link):
            raise ValueError(f"Invalid publisher link {link}")
        yield dict(name=words(cells[2]), visits=int(visits), pv=int(views), path=link)


def confirm_scope(doc, record):
    rows = [r.xpath("./td") for r in doc.xpath("//tr[td]") if words(r).startswith("Novembre 2026")]
    if len(rows) != 1 or [words(rows[0][i]).replace(" ", "") for i in (1, 5)] != [
        str(record["visits"]),
        str(record["pv"]),
    ]:
        raise ValueError("Profile and ranking disagree")
    names = [
        domain(t.strip())
        for t in doc.xpath('//div[@id="support-informations-domains-list"]/span/text()')
    ]
    counts = doc.xpath('//span[@class="support-informations-card-domains-count"]/text()')
    if not names or len(counts) != 1 or len(names) != int(counts[0]):
        raise ValueError("Incomplete publisher scope")
    return sorted(names)


def czech_rows(doc):
    headings = " ".join(words(tr) for tr in doc.xpath("//tr")[:2])
    if "Návštěvy (zhlédnutí)" not in headings or "dnes" not in headings:
        raise ValueError("Unexpected TOPlist metrics")
    for row in doc.xpath('//tr[starts-with(@id,"_")]'):
        cells = row.xpath("./td")
        target = urlsplit(cells[1].xpath("./a/@href")[0])
        if target.scheme not in ("http", "https") or not target.hostname:
            continue
        code = row.get("id")[1:]
        if not code.isdigit() or f"/stat/{code}/" not in cells[-1].xpath(".//a/@href"):
            raise ValueError("Ambiguous site identifier")
        match = re.fullmatch(r"(\d+)\s*\((\d+)\)", words(cells[4]))
        if not match:
            raise ValueError("Unexpected partial-day count")
        visits, pv = map(int, match.groups())
        if not visits or not pv:
            continue
        if pv < visits:
            raise ValueError("Invalid TOPlist depth")
        yield dict(code=code, host=domain(target.hostname), visits=visits, pv=pv)


def czech_panel(folder):
    records = []
    files = {}
    for path in sorted(folder.glob("*.json")):
        meta = load(path)
        doc = path.with_suffix("")
        when = datetime.fromisoformat(meta["at"])
        if (
            when.tzinfo is None
            or str(when.astimezone(ZoneInfo("Europe/Prague")).date()) != "2026-12-17"
        ):
            raise ValueError("Partial-day data from different dates")
        match = re.fullmatch(re.escape(TOP) + r"([a-z-]+)/(?:[0-9]+/)?", meta["url"])
        if not match:
            raise ValueError("Wrong TOPlist link")
        files[path.stem] = dict(**meta, sha256=digest(doc))
        for r in czech_rows(page(doc)):
            records.append(dict(**r, sector=match[1], source=path.stem))
    # Avoid giving multiple subdomains or repeat listings their own folds.
    ids = Counter(r["code"] for r in records)
    roots = Counter(".".join(r["host"].split(".")[-2:]) for r in records)
    rows = [
        r
        for r in records
        if ids[r["code"]] == 1 and roots[".".join(r["host"].split(".")[-2:])] == 1
    ]
    return dict(files=files, rows=rows)


def french_panel(folder):
    files = {}
    rows = []
    for sector in ("gp", "pro"):
        files[sector] = dict(url=RANKING + sector, sha256=digest(folder / sector))
        for r in acpm_rows(page(folder / sector)):
            profile = folder / "cert" / r["path"].split("/")[3]
            sites = confirm_scope(page(profile), r)
            rows.append(dict(**r, domains=sites, sector=sector, sha256=digest(profile)))
    if len({r["path"] for r in rows}) != len(rows):
        raise ValueError("Duplicate publisher")
    return dict(files=files, rows=rows)


def chrome(path, targets):
    if digest(path) != CRUX_HASH:
        raise ValueError("Expected November 2026 CrUX archive")
    counts = defaultdict(lambda: [0, 0.0])
    with gzip.open(path, "rt") as f:
        for r in csv.DictReader(f):
            host = r["origin"].split("://")[1].partition(":")[0]
            while "." in host:
                if host in targets:
                    counts[host][0] += 1
                    counts[host][1] += 1_000_000 / int(r["rank"])
                host = host.partition(".")[2]
    return counts


def attach_signals(panel, network, origins):
    for row in panel["rows"]:
        if len(row["domains"]) != 1:
            continue
        name = row["domains"][0]
        if name in network:
            row["graph"] = network[name]
        if name in origins:
            row["chrome"] = origins[name]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("crux", type=Path)
    args = parser.parse_args()
    cz = czech_panel(args.directory / "tops")
    fr = french_panel(args.directory)
    targets = {r["domains"][0] for r in fr["rows"] if len(r["domains"]) == 1}
    with fetch("us") as response, gzip.GzipFile(fileobj=response) as f:
        network = graph(prefix(f, "us", government_only=False), targets, hosts=False)
    attach_signals(fr, network, chrome(args.crux, targets))
    if sum("graph" in row and "chrome" in row for row in fr["rows"]) < 100:
        raise ValueError("Insufficient public-signal matches for this snapshot")
    write_json(STUDIES / "sectors.json", dict(fr=fr, cz=cz))
