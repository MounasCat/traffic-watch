"""A challenger for dated small sites using the same public documents as V37.

No linked destinations are visited. All folds use the same transformation.
The month, robust loss and sitemap treatment are fixed for paired evaluation.
"""

import json
import re
from dataclasses import dataclass, replace
from datetime import date
from hashlib import sha256
from math import fsum, log1p
from urllib.parse import urljoin, urlsplit

from lxml import html

from . import cold_reference, small_capacity, small_site, small_v36
from .small_public import peer_range

_SKIP = {"noscript", "script", "style", "svg", "template"}
_SUPPLEMENTARY = re.compile(
    r"statistic|(?:^|[^a-z])(?:count(?:er)?s?|stats?|analytics|umami|visitors?|metrics?|traffic|icp|"
    r"copyrights?|credits?|badges?|licenses?|tracker|views?|pageviews?|pv|uv)(?:$|[^a-z])",
    re.I,
)


_DISCLOSURE = re.compile(
    r"(?:统计|计数|访客|浏览量|页面浏览|访问量|站点流量|流量数据|(?:^|[^a-z])(?:hits?|analytics|statistics?|"
    r"stats?|counter|tracker|tracking|pv|uv|pageviews?|umami|views?|visitors?|clicks?|plausible|matomo|"
    r"metrics?|traffic|dashboard|share|shared)(?:$|[^a-z]))",
    re.I,
)
_LEGAL = re.compile(
    r"备案|网安|公网安|icp|beian|bei-an|miit\.gov\.cn|gongwang|gongan|mps\.gov\.cn", re.I
)


@dataclass(frozen=True)
class HomeContext:
    # The same external host is counted once. A path wins over a root link.
    roots: int
    paths: int
    # A date exactly 30 days old contributes 0.5. Dates are de-duplicated.
    recent_mass: float


def inspect_home(raw: bytes, host: str, as_of: date = small_site.AS_OF) -> HomeContext:
    """Work on the same capped HTML as V36. Do not supply values from users."""
    if not raw.strip() or len(raw) > 4_000_000:
        raise ValueError("Unsupported homepage")
    tree = html.document_fromstring(raw, parser=html.HTMLParser(encoding="utf-8", no_network=True))
    days = [(as_of - day).days for day in small_site.publication_dates(tree, as_of)]

    domains = set()
    deep = set()
    for node in tree.xpath("//body//a[@href]"):
        if any(
            v.tag in _SKIP
            or "hidden" in v.attrib
            or v.get("aria-hidden", "").lower() == "true"
            or _SUPPLEMENTARY.search(v.get("class", "") + " " + v.get("id", ""))
            for v in (node, *node.iterancestors())
        ):
            continue
        try:
            url = urlsplit(urljoin("https://" + host + "/", node.get("href", "").strip()))
        except ValueError:
            continue
        name = url.hostname
        if (
            url.scheme not in {"http", "https"}
            or not name
            or url.username is not None
            or name == host
        ):
            continue
        label = " ".join(
            node.xpath(
                ".//text()[not(ancestor::script or ancestor::svg or ancestor::style)] "
                "| @title | @aria-label | .//img/@alt"
            )
        )
        # Exclude statistics, share links and registration disclosures.
        ref = name + " " + url.path + " " + label
        if _DISCLOSURE.search(ref) or _LEGAL.search(ref):
            continue
        domains.add(name)
        if url.path.strip("/"):
            deep.add(name)
    return HomeContext(len(domains - deep), len(deep), fsum(30 / (30 + d) for d in days))


TABLE = cold_reference.model_file("cold-cadence.json")
DIGEST = "79d3aa8290b80db352ac5cd1115990f3ebd5262d7517af9caf24269bdff55837"


def contexts():
    """Pinned home aggregates only. No pageview labels are in this table."""
    data = TABLE.read_bytes()
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError("Different homepage context table")
    return json.loads(data)


def evidence(raw, host):
    features = inspect_home(raw, host)
    return dict(
        homeSha256=sha256(raw).hexdigest(),
        roots=features.roots,
        paths=features.paths,
        recentMass=features.recent_mass,
    )


def check(record, home=None):
    if not isinstance(record, dict) or set(record) != {
        "homeSha256",
        "roots",
        "paths",
        "recentMass",
    }:
        raise ValueError("Unexpected page features")
    counts = (record["roots"], record["paths"])
    mass = record["recentMass"]
    if (
        not re.fullmatch(r"[a-f0-9]{64}", record["homeSha256"])
        or any(type(v) is not int or v < 0 for v in counts)
        or type(mass) not in (float, int)
        or not 0 <= mass <= 10_000
    ):
        raise ValueError("Invalid homepage signals")
    if home is not None and (
        home["homeSha256"] != record["homeSha256"]
        or not 0 <= mass <= home["datedDays"]
        or (mass == 0) != (home["datedDays"] == 0)
    ):
        raise ValueError("Homepage signals do not match")
    return HomeContext(*counts, mass)


def adjust(landing, values, context):
    """Keep the sparse group and first three axes of the V37 design intact."""
    x = values.copy()
    if not landing:
        x[3] = log1p(context.roots + context.paths / 2)
        x[4] += log1p(context.recent_mass)
    return x


def forecast(host, home, snapshot, record, *, exclude=(), transform=adjust):
    """Use one transformation for the target, all training peers and every fold."""
    # The held-out site uses its own snapshot, never its row in the archive.
    target = check(record, home)
    table = contexts()
    pool = cold_reference.peers(host, exclude=exclude)
    for name, peer in pool.items():
        values = transform(peer.landing, peer.features, check(table[name]))
        pool[name] = replace(peer, features=values)

    def rule(home, snapshot=None):
        sparse, x = small_capacity.features(home, snapshot)
        return sparse, transform(sparse, x, target)

    sparse, x = rule(home, snapshot)
    model = small_v36.estimator(pool, sparse, exclude=host, rule=rule)
    result = small_v36.predict(host, home, snapshot, pool, models={sparse: model}, rule=rule)
    return peer_range(result, model, x)
