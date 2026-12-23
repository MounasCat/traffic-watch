"""Experimental homepage link weights on the fixed V36 development panel.

Run python -m traffic_watch.small_links --check for an offline replay.
Optional repeated --cache DIR arguments additionally rebuild both link counts
from the original public homepages, identified by their SHA-256 digests.
The 38 November sites informed this rule. No split here is a new blind test.
"""

import argparse
import re
from dataclasses import replace
from hashlib import sha256
from math import exp, log, log1p
from pathlib import Path
from statistics import mean
from urllib.parse import urljoin, urlsplit

from lxml import html

from . import small_capacity as capacity
from . import small_v36 as initial
from .cn_external import read_source
from .cn_history import metrics
from .io import write_json
from .signal_sources import STUDIES, load
from .sitemap_month import homepage
from .small_site import MONTH, home_signals, validate_home

INPUT = STUDIES / "small-links.json"
RESULTS = STUDIES / "small-links-results.json"
INPUT_SHA = "70393ef516430804782f9db253afb0e981370b0b066526e76a3dc396cce75c1e"

_CREDIT = re.compile(
    r"(?:^|[^a-z])(?:copyrights?|credits?|badges?|powered[-_]?by|licenses?|icp)(?:$|[^a-z])",
    re.I,
)
_CHANNELS = frozenset({"discord.gg", "t.me", "qm.qq.com", "qun.qq.com"})


def link_mix(raw: bytes, host: str) -> dict:
    """Retain two counts. A domain in both the footer and the body gets full credit."""
    tree = html.document_fromstring(raw, parser=html.HTMLParser(encoding="utf-8", no_network=True))
    domains = set()
    content = set()
    channels = set()
    for anchor in tree.xpath("//a[@href]"):
        try:
            ref = urlsplit(urljoin("https://" + host + "/", anchor.get("href").strip()))
        except ValueError:
            continue
        name = ref.hostname
        if (
            ref.scheme not in ("https", "http")
            or not name
            or ref.username is not None
            or name == host
        ):
            continue
        domain = name.removeprefix("www.")
        domains.add(domain)
        if ref.scheme == "https" and name in _CHANNELS:
            channels.add(name)
        credit = any(
            node.tag == "footer" or _CREDIT.search(node.get("class", "") + " " + node.get("id", ""))
            for node in (anchor, *anchor.iterancestors())
        )
        if not credit:
            content.add(domain)
    return {"creditOnly": len(domains - content), "chatOrigins": len(channels)}


def link_feature(home: dict, mix: dict) -> float:
    """Half-weight footer-only credits and add one per linked chat provider.

    These are weak signs of public reach. No claim of followers or visits
    is made, and no account, destination or tracker is persisted.
    """
    n = home["external"]
    if (
        set(mix) != {"creditOnly", "chatOrigins"}
        or any(type(v) is not int or not 0 <= v <= n for v in mix.values())
        or mix["chatOrigins"] > len(_CHANNELS)
    ):
        raise ValueError("Invalid external link counts")
    return log1p(n - mix["creditOnly"] / 2 + mix["chatOrigins"])


def features(home, sitemap=None):
    """Preserve capacity, subgroup and translation rules. Change only external links."""
    group, values = capacity.features(home, sitemap)
    values[3] = link_feature(home, home["mix"])
    return group, values


def _bind(host, home, raw, snapshot):
    """Check the original page inputs before adding the two optional counts."""
    if homepage(host) != host:
        raise ValueError("Expected a normalized hostname")
    base = home_signals(raw, host)
    validate_home(base, sha256(raw).hexdigest(), snapshot)
    observed = dict(base, mix=link_mix(raw, host))
    if home != base and home != observed:
        raise ValueError("Homepage does not match supplied features")
    return observed


def _panels(caches=()):
    """Reuse the unchanged November calibration and its historical medians."""
    homes, sites, control = capacity.panel()
    if sha256(INPUT.read_bytes()).hexdigest() != INPUT_SHA:
        raise ValueError("Changed link snapshot")
    counts = load(INPUT)
    if counts.keys() != homes.keys():
        raise ValueError("Incomplete homepage coverage")
    enriched = {}
    for host, home in homes.items():
        mix = counts[host].copy()
        digest = home["homeSha256"]
        if mix.pop("homeSha256") != digest:
            raise ValueError("Link counts belong to a different homepage")
        link_feature(home, mix)
        enriched[host] = dict(home, mix=mix)
        if caches:
            cache = next((p for p in caches if (p / digest).is_file()), None)
            if cache is None:
                raise ValueError(f"Missing homepage {digest}")
            raw = read_source(sites[host]["source"][host][0], cache)
            _bind(host, enriched[host], raw, sites[host].get("map"))

    # The six historical-only sites receive predictions but never train the model.
    pool = {}
    for host, peer in control.items():
        _, values = features(enriched[host], sites[host].get("map"))
        pool[host] = replace(peer, features=values)
    return enriched, sites, pool, control


def panel(caches=()):
    """Return enriched homepages, fixed sites and peers for predict()."""
    return _panels(caches)[:3]


def predict(host, home, snapshot, raw, pool=None):
    """Estimate from homepage bytes and an optional map. Never follow a link.

    Use panel()[2] as a reusable training pool. The target and its www alias
    are left out of both the point model and its interval calibration.
    """
    enriched = _bind(host, home, raw, snapshot)
    if pool is None:
        pool = panel()[2]
    return initial.predict(host, enriched, snapshot, pool, rule=features)


def _summary(rows, key):
    points = [dict(r[key], host=r["host"], actual=r["actual"]) for r in rows]
    pairs = [(min(r["estimate"], r["actual"]), max(r["estimate"], r["actual"])) for r in points]
    return dict(
        **metrics(points),
        geometricMean=round(exp(mean(log(b / a) for a, b in pairs)), 4),
        atLeast3=sum(b >= 3 * a for a, b in pairs),
        atLeast5=sum(b >= 5 * a for a, b in pairs),
    )


def _batches(legacy, all_hosts):
    """Group by the first study in which each development site appeared."""
    remaining = set(legacy)
    batches = {}
    for study in ("cn-months", "cn-external", "cn-extra-months"):
        members = remaining & load(STUDIES / f"{study}.json")["sites"].keys()
        batches[study] = members
        remaining -= members
    batches["firstFollowup"] = remaining
    batches["reused"] = all_hosts - legacy
    return batches


def replay(caches=()):
    """Use identical domain-held-out folds, labels and dates for both designs.

    Earlier months reuse November's page structure to stress-test error.
    They are repeated observations, not prospective monthly forecasts.
    """
    homes, sites, pool, control = _panels(caches)
    legacy = set(initial.panel()[2])
    batches = _batches(legacy, set(pool))

    def case(host, training):
        # Explicit exclusion prevents a target's earlier months from affecting
        # its feature fit, calibration labels or leave-one-out interval.
        peers = sorted(training - {host})
        home, doc = homes[host], sites[host].get("map")
        before = capacity.predict(host, home, doc, {h: control[h] for h in peers})
        after = initial.predict(host, home, doc, {h: pool[h] for h in peers}, rule=features)
        return dict(host=host, filing=bool(sites[host].get("filing")), capacity=before, links=after)

    def november(host, training):
        return dict(case(host, training), month=MONTH, actual=pool[host].actual)

    rows = {"november": [], "earlier": [], "legacy": [], "byBatch": []}
    for host in sorted(homes):
        record = case(host, set(pool))
        for month, obs in sorted(sites[host]["months"].items()):
            if month > MONTH:
                raise ValueError("Unexpected later month")
            key = "november" if month == MONTH else "earlier"
            rows[key].append(dict(record, month=month, actual=obs["pageviews"]))
        if host in legacy:
            rows["legacy"].append(november(host, legacy))
    for batch, held in batches.items():
        for host in sorted(held):
            rows["byBatch"].append(dict(november(host, pool.keys() - held), batch=batch))
    groups = dict(
        **rows,
        reused=[r for r in rows["byBatch"] if r["batch"] == "reused"],
        filing=[r for r in rows["november"] if r["filing"]],
    )
    checks = {
        group: {key: _summary(items, key) for key in ("capacity", "links")}
        for group, items in groups.items()
    }
    return dict(reference=MONTH, checks=checks, **rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, action="append", help="Directory of SHA-256 files")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = replay(args.cache)
    if args.check:
        if result != load(RESULTS):
            parser.error("Outdated homepage link study")
    else:
        write_json(RESULTS, result)
    print(result["checks"])
