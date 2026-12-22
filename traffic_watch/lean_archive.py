"""Replay archived public ACPM rankings and scope evidence for the fixed November cohort.

Run python -m traffic_watch.lean_archive --fetch once to cache the pinned ranges.
Later runs verify the export offline. No production model or features read these totals.
"""

import argparse
import base64
import gzip
import hashlib
import re
import time
from pathlib import Path
from urllib.request import Request, urlopen

from lxml import html

from .io import staged_file
from .sector_sources import ACPM, RANKING, domain, words
from .sector_study import independent
from .signal_sources import ROOT, STUDIES, load

ARCHIVE = STUDIES / "lean-archive.json"
CACHE = ROOT / ".local/lean/outtime/pins"
MONTHS = {
    "2026-05": "MAI 2026",
    "2026-07": "JUILLET 2026",
    "2026-08": "AOÛT 2026",
    "2026-09": "SEPTEMBRE 2026",
    "2026-10": "OCTOBRE 2026",
}
SECTORS = {"gp": "GRAND PUBLIC", "pro": "PROFESSIONNELS"}
WARC = (
    r"https://data\.commoncrawl\.org/crawl-data/CC-MAIN-2026-\d{2}/segments/\d+\.\d+"
    r"/warc/CC-MAIN-\d+-\d+-\d+\.warc\.gz"
)


def publishers():
    """Use the same independence and feature availability criteria as reach.cohorts."""
    return {
        ACPM + r["path"]: r
        for r in independent(load(STUDIES / "sectors.json")["fr"]["rows"])
        if len(r["domains"]) == 1 and "graph" in r and "chrome" in r
    }


def load_rows():
    return load(ARCHIVE)["rows"]


def document(blob, pin):
    if len(blob) != pin["length"] or hashlib.sha256(blob).hexdigest() != pin["sha256"]:
        raise ValueError("Corrupt Common Crawl range")
    header, block = gzip.decompress(blob).split(b"\r\n\r\n", 1)
    metadata = dict(line.split(": ", 1) for line in header.decode().splitlines()[1:])
    http, body = block.removesuffix(b"\r\n\r\n").split(b"\r\n\r\n", 1)
    digest = base64.b32encode(hashlib.sha1(body).digest()).decode()
    if (
        "WARC-Truncated" in metadata
        or metadata["WARC-Type"] != "response"
        or metadata["WARC-Target-URI"] != pin["url"]
        or metadata["WARC-Date"] != pin["at"]
        or metadata["WARC-Record-ID"] != f"<urn:uuid:{pin['recordId']}>"
        or metadata["WARC-Payload-Digest"] != f"sha1:{digest}"
        or int(metadata["Content-Length"]) != len(block) - 4
        or not http.startswith(b"HTTP/1.1 200 ")
    ):
        raise ValueError("Incomplete or different WARC response")
    return html.fromstring(body, parser=html.HTMLParser(encoding="utf-8", no_network=True))


def read_pin(pin, cache, fetch):
    size, start = pin["length"], pin["offset"]
    if (
        not re.fullmatch(WARC, pin["archive"])
        or not re.fullmatch("[0-9a-f]{64}", pin["sha256"])
        or start < 0
        or not 0 < size <= 500_000
    ):
        raise ValueError("Invalid Common Crawl reference")
    path = cache / pin["sha256"]
    if not path.exists() and fetch:
        time.sleep(1)
        req = Request(pin["archive"], headers={"Range": f"bytes={start}-{start + size - 1}"})
        with urlopen(req, timeout=30) as response:
            if response.status != 206:
                raise ValueError("Server did not return a byte range")
            blob = response.read(size + 1)
        doc = document(blob, pin)
        with staged_file(path) as tmp:
            tmp.write_bytes(blob)
        return doc
    return document(path.read_bytes(), pin)


def totals(visits, views):
    v, p = words(visits).replace(" ", ""), words(views).replace(" ", "")
    if not v.isdecimal() or not p.isdecimal() or not 0 < int(v) <= int(p):
        raise ValueError("Invalid monthly totals")
    return int(v), int(p)


def ranking(doc, pin, known):
    sector = pin["url"].removeprefix(RANKING)
    title = words(doc.xpath("//h1")[0]).upper()
    prefix = f"CLASSEMENT UNIFIÉ SITES WEB {SECTORS[sector]} "
    month = pin["month"]
    header = [words(c) for c in doc.xpath("//tr[th]")[0].xpath("./th")]
    if (
        title != prefix + MONTHS[month]
        or month >= pin["at"][:7]
        or header[3] != "Visites Totales"
        or header[7] != "Pages Vues Totales"
    ):
        raise ValueError("Wrong ranking period, sector or metrics")
    for row in doc.xpath("//tr[td]"):
        cells = row.xpath("./td")
        paths = cells[2].xpath("./a/@href")
        match = known.get(ACPM + paths[0]) if len(paths) == 1 else None
        if not match or match["sector"] != sector or match["name"] != words(cells[2]):
            continue
        if words(cells[3]) == words(cells[7]) == "-":
            continue
        yield (month, match["domains"][0]), totals(cells[3], cells[7])


def scope(doc, host):
    """Reject even ambiguous second entries, e.g. a second host with a numeric suffix."""
    names = doc.xpath('//div[@id="support-informations-domains-list"]/span/text()')
    counts = doc.xpath('//span[@class="support-informations-card-domains-count"]/text()')
    if len(counts) != 1 or not names or len(names) != int(counts[0]):
        raise ValueError("Incomplete domain declaration")
    return len(names) == 1 and domain(names[0].strip()) == host


def profile(doc, month):
    result = []
    for row in doc.xpath("//tr[td]"):
        cells = row.xpath("./td")
        if len(cells) < 6 or words(cells[0]).upper() != MONTHS[month]:
            continue
        header = [words(c) for c in row.xpath("ancestor::table[1]//tr[th]/th")]
        if header[1] != "Visites Totales" or header[5] != "Pages Vues Totales":
            raise ValueError("Wrong profile metrics")
        result.append(totals(cells[1], cells[5]))
    if len(result) != 1:
        raise ValueError("Missing or duplicate profile month")
    return result[0]


def rebuild(sources, cache=CACHE, fetch=False):
    known = publishers()
    observations, verified, excluded = {}, {}, set()
    for pin in sources:
        doc = read_pin(pin, cache, fetch)
        if pin["url"].startswith(RANKING):
            for key, pair in ranking(doc, pin, known):
                if key in observations:
                    raise ValueError("Duplicate ranking observation")
                observations[key] = pair
        else:
            host = known[pin["url"]]["domains"][0]
            if not scope(doc, host):
                excluded.add(host)
                continue
            month = pin["month"]
            if month >= pin["at"][:7]:
                raise ValueError("Profile precedes reporting close")
            if (month, host) in verified:
                raise ValueError("Duplicate profile")
            verified[month, host] = profile(doc, month)
    if any(observations.get(key) != pair for key, pair in verified.items()):
        raise ValueError("Profile and ranking disagree")
    rows = [
        dict(month=m, domain=h, pv=pair[1], verified=(m, h) in verified)
        for (m, h), pair in sorted(observations.items())
        if h not in excluded
    ]
    return rows, sorted(excluded)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--fetch", action="store_true", help="Download missing pinned WARC ranges")
    args = parser.parse_args()
    panel = load(ARCHIVE)
    rows, excluded = rebuild(panel["sources"], args.cache, args.fetch)
    if rows != panel["rows"] or excluded != panel["excluded"]:
        raise ValueError("Replayed rankings or publisher scope differ from export")
    print(f"Replayed {len(rows)} site-months, {sum(r['verified'] for r in rows)} verified")


if __name__ == "__main__":
    main()
