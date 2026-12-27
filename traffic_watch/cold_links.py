"""A separate research estimate for dated homepages with no usable sitemap.

A missing sitemap removes two important features. Train in the observable
space and add one count of public links outside directory files. These links
are not clicks. Only the explicit GitHub option performs an external search.
"""

import json
import os
import re
import subprocess
from dataclasses import replace
from hashlib import sha256
from math import log1p

from . import cold_activity, cold_cadence, cold_reference, small_capacity, small_site
from .sitemap_month import homepage

MODEL = "v40-home-links"
TABLE = cold_reference.model_file("cold-link-reference.json")
DIGEST = "5ae32c2f4b7787f548c1a4efa92aa7b6a408a18d8da1b0915cc7a56a85332eb6"
DIRECTORY = re.compile(
    r"friend|links?|linkroll|blogroll|blog-list|bookmarks?|rss-|feeds?|navigation", re.I
)
DOCUMENT = re.compile(r"\.(mdx?|org|rst|adoc|asciidoc|markdown|txt)$", re.I)
IGNORE = re.compile(
    r"(^|/)(?:CNAME|robots|license|changelog|security|_?config|readme.license|sitemap)(\W|$)",
    re.I,
)


def count(triple, limit=100):
    """An owner in both a directory and an article is excluded entirely."""
    files, owners, directories = triple
    valid = all(type(n) is int for n in triple)
    if not valid or not 0 <= directories <= owners <= files <= limit:
        raise ValueError("Unexpected reference count")
    return owners - directories


def reference(limit=100):
    raw = TABLE.read_bytes()
    if sha256(raw).hexdigest() != DIGEST or limit not in (55, 100):
        raise ValueError("Different public link snapshot or limit")
    return {h: count(row[str(limit)], limit) for h, row in json.loads(raw)["sites"].items()}


def extract(host, response):
    """Collapse public file snippets to three counts. Never retain identifiers."""
    if (
        not isinstance(response, dict)
        or response.get("incomplete_results") is not False
        or not isinstance(response.get("items"), list)
    ):
        raise ValueError("Incomplete GitHub search")
    items = response["items"]
    total = response.get("total_count")
    if type(total) is not int or len(items) != min(100, total):
        raise ValueError("Truncated GitHub search")
    prefix = re.compile(r"https://" + re.escape(host) + r"""(?=[/#?\s,;!'"<>\]\)]|$)""", re.I)
    owners, directories = set(), set()
    for row in items:
        repo = row["repository"]
        if repo["private"] is not False:
            raise ValueError("Expected only public results")
        owner = repo["owner"]["login"].lower()
        if not owner or owner == "mounascat" or owner in host.split("."):
            continue
        path = row["path"]
        directory = DIRECTORY.search(path)
        if IGNORE.search(path) or not (directory or DOCUMENT.search(path)):
            continue
        snippets = row.get("text_matches")
        if not snippets:
            raise ValueError("No public snippet to check")
        if any(prefix.search(record["fragment"]) for record in snippets):
            owners.add(owner)
            if directory:
                directories.add(owner)
    return [len(items), len(owners), len(directories)]


def search(host):
    """Ask the user's GitHub CLI for a single public search, without a shell."""
    host = homepage(host)
    query = f'"https://{host}" is:public -repo:MounasCat/traffic-watch'
    response = subprocess.run(
        [
            "gh",
            "api",
            "--hostname",
            "github.com",
            "--method",
            "GET",
            "-H",
            "Accept: application/vnd.github.text-match+json",
            "-f",
            "q=" + query,
            "-f",
            "per_page=100",
            "search/code",
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={**os.environ, "GH_PROMPT_DISABLED": "1"},
        timeout=25,
        check=True,
    )
    return extract(host, json.loads(response.stdout))


def eligible(home):
    """Keep ordinary refusals and the separate group-center estimates intact."""
    if not home["links"] or not (home["datedDays"] or home["archive"]):
        return False
    sparse, _ = small_capacity.features(home)
    return not sparse


def features(values, context, links):
    if type(links) is not int or not 0 <= links <= 100:
        raise ValueError("Unexpected number of citing owners")
    # Drop both sitemap features for every training row and every target.
    x = cold_activity.adjust(False, [None, None, *values[2:]], context)
    return [*x[2:], log1p(links)]


def forecast(host, home, record, links, *, exclude=(), limit=100):
    """Fit with the target's entire domain and any held-out sources removed."""
    if not eligible(home):
        return None
    context = cold_cadence.check(record, home)
    _, values = small_capacity.features(home)
    target = features(values, context, links)
    contexts, refs = cold_cadence.contexts(), reference(limit)
    rows = []
    for name, peer in cold_reference.peers(host, exclude=exclude).items():
        if not peer.landing:
            x = features(peer.features, cold_cadence.check(contexts[name]), refs[name])
            rows.append(replace(peer, features=x))
    # Without at least eight peers the fit has no site-specific slopes.
    if len(rows) < small_site.MIN_FEATURE_PEERS:
        return None
    return round(small_site.fit(rows).predict(target))


def compare(host, site, record):
    home = site["home"]
    if site["map"] is not None or not eligible(home):
        return dict(model=MODEL, status="not-applicable")
    try:
        counts = search(host)
        n = count(counts)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError):
        # A failed search must never masquerade as zero links or erase V37.
        return dict(model=MODEL, status="unavailable")
    point = forecast(host, home, record, n)
    if point is None:
        return dict(model=MODEL, status="not-applicable")
    return dict(model=MODEL, status="estimated", files=counts[0], owners=n, estimate=point)
