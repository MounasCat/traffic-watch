"""Experimental coverage check for documentation published with Docsify.

Keep the main abstention. A list of articles from a public navigation file
can support a separate size-only estimate. It is not a verified sitemap.
"""

import argparse
import re
from dataclasses import replace
from hashlib import sha256
from math import log1p
from pathlib import Path

from lxml import html

from .cn_external import read_source
from .io import json_bytes
from .public_information import permits_links
from .signal_sources import STUDIES, load
from .small_capacity import panel
from .small_site import MONTH, Forecast

HOST = "devexp.cn"
INPUT = STUDIES / "small-lock-devexp-01.json"
OUTPUT = STUDIES / "devexp-sidebar.json"
SIDEBAR = "https://" + HOST + "/_sidebar.md"
CONFIG = re.compile(r"^\s*loadSidebar\s*:\s*true\s*,?\s*$", re.M)
LINK = re.compile(
    r"^\s*(?:[-*+]\s+)+\[[^\]\r\n]{1,300}\]\("
    r"(/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9._-]+\.md)\)\s*$"
)


def navigation(page, sidebar):
    tree = html.document_fromstring(page, parser=html.HTMLParser(no_network=True))
    if not permits_links(tree) or not tree.xpath(
        '//script[@src="//cdn.jsdelivr.net/npm/docsify@4" or '
        '@src="https://cdn.jsdelivr.net/npm/docsify@4"]'
    ):
        raise ValueError("No unambiguous Docsify installation")
    scripts = [s for s in tree.xpath("//script[not(@src)]/text()") if "window.$docsify" in s]
    if (
        len(scripts) != 1
        or "basePath" in scripts[0]
        or not CONFIG.search(scripts[0])
        or len(CONFIG.findall(scripts[0])) != scripts[0].count("loadSidebar")
    ):
        raise ValueError("Unsupported sidebar configuration")
    if len(sidebar) > 512_000:
        raise ValueError("Navigation file too large")
    lines = sidebar.decode("utf-8-sig").splitlines()
    if any(line.lstrip().startswith(("~~~", "```")) for line in lines):
        raise ValueError("Unexpected code block")
    pages = {m[1] for line in lines if (m := LINK.fullmatch(line))}
    sections = {p.rpartition("/")[0] for p in pages}
    if len(pages) < 5 or not sections:
        raise ValueError("Too few article links")
    return len(pages), len(sections)


def estimate(pages, sections, host):
    """Fit a size model on already frozen, mapped article feeds only."""
    _, sites, pool = panel()
    mapped = {}
    for h, peer in pool.items():
        snapshot = sites[h].get("map")
        if peer.landing or not snapshot:
            continue
        # A full navigation tree differs from the number of homepage links.
        # Match on the two inventory counts shared with actual sitemaps.
        values = [log1p(snapshot[k]) for k in ("content", "directories")]
        mapped[h] = replace(peer, features=values)
    model = Forecast(
        mapped, False, host, features=lambda home, doc: (False, [log1p(pages), log1p(sections)])
    )
    output = model.predict(
        host, dict(links=0, datedDays=0, daysSince=None, external=0, archive=False)
    )
    return {k: output[k] for k in ("estimate", "low", "high", "sites")}


def study(folder=None):
    frozen = load(INPUT)["sites"][HOST]
    if frozen["capacity"] is not None or frozen["map"] is not None:
        raise ValueError("Original method was expected to abstain")
    if folder:
        home = read_source({"sha256": frozen["home"]["homeSha256"]}, folder)
        raw = (folder / "sidebar.md").read_bytes()
        pages, sections = navigation(home, raw)
        digest = sha256(raw).hexdigest()
    else:
        row = load(OUTPUT)
        pages, sections, digest = row["pages"], row["sections"], row["sha256"]
    return dict(
        host=HOST,
        month=MONTH,
        source=SIDEBAR,
        sha256=digest,
        pages=pages,
        sections=sections,
        method="markdown-sidebar",
        **estimate(pages, sections, HOST),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = study(args.cache)
    if args.check:
        if data != load(OUTPUT):
            parser.error("Navigation forecast differs from the original lock")
    elif args.cache:
        with OUTPUT.open("xb") as output:
            output.write(json_bytes(data))
    else:
        parser.error("Specify --check or --cache")
    print(data)
