"""Public regional-only candidates without a domain graph. Match one exact HTTPS origin."""

import argparse
import gzip
import re
from pathlib import Path

import numpy as np

from .io import write_json
from .reach import score
from .reach_sources import CHROME, DIGESTS, INDEX, verified
from .regional_sources import CN_MONTHS, COUNTRY, DIGEST, chrome
from .sector_study import independent
from .signal_sources import PUBLIC, STUDIES, load

TIERS = (100000, 500000)


def homes(lines):
    # Do not climb to parents from service, student, or hosted subdomains.
    if next(lines).strip() != "origin,rank":
        raise ValueError("Unexpected Chrome snapshot")
    for line in lines:
        origin, bucket = line.strip().split(",")
        if int(bucket) not in TIERS:
            continue
        match = re.fullmatch(
            r"https://((?:www\.)?[a-z0-9-]+\.(?:[a-z]{2,}|(?:edu|com|org|net)\.cn))", origin
        )
        if match:
            yield match[1], int(bucket)


def collect(folder):
    stable = None
    for month in (202609, 202610, 202611):
        path = verified(
            folder / ("cn.gz" if month == 202611 else f"cn{month}.gz"),
            COUNTRY.format("cn").replace("202611", str(month)),
            CN_MONTHS.get(month, DIGEST["cn"]),
        )
        with gzip.open(path, "rt") as lines:
            seen = set(homes(lines))
        stable = seen if stable is None else stable & seen
    index = load(INDEX)["rows"]
    candidates = {
        h.removeprefix("www."): (h, t)
        for h, t in sorted(stable)
        if h.removeprefix("www.") not in index
    }
    fr = {
        r["domains"][0]: r
        for r in independent(load(STUDIES / "sectors.json")["fr"]["rows"])
        if len(r["domains"]) == 1
    }
    names = candidates.keys() | fr.keys()
    origins = {}
    for tag in ["world", *DIGEST]:
        world = tag == "world"
        path = verified(
            folder / f"{tag}.gz",
            CHROME.format("202611") if world else COUNTRY.format(tag),
            DIGESTS["202611"] if world else DIGEST[tag],
        )
        with gzip.open(path, "rt") as f:
            for h, r in chrome(f, names).items():
                origins.setdefault(h, []).append((tag, r))

    def eligible(h, market, t):
        # No global hit or other market, no other origin in this domain.
        return origins.get(h) == [(market, [1, 1_000_000 // t, t, 1_000_000 // t, t])]

    peers = []
    for h, r in fr.items():
        for t in TIERS:
            if eligible(h, "fr", t):
                peers.append(
                    dict(host=h, tier=t, pv=r["pv"], url="https://www.acpm.fr" + r["path"])
                )
    matches = {
        h: t for root, (h, t) in candidates.items() if root not in fr and eligible(root, "cn", t)
    }
    return dict(month="2026-11", peers=peers, hosts=matches)


def estimate(peers, tier):
    group = [r["pv"] for r in peers if r["tier"] == tier]
    if len(group) < 5:
        raise ValueError("Insufficient reference sites")
    return float(np.exp(np.mean(np.log([r["pv"] for r in peers])))), float(
        np.exp(np.mean(np.log(group)))
    )


def check(peers):
    rows = []
    for site in peers:
        rest = [r for r in peers if r["host"] != site["host"]]
        baseline, point = estimate(rest, site["tier"])
        rows.append(dict(**site, baseline=baseline, estimate=point))
    return {
        k: score(np.abs(np.log([r[k] / r["pv"] for r in rows]))) for k in ("baseline", "estimate")
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    data = collect(parser.parse_args().cache)
    print(len(data["hosts"]), len(data["peers"]), check(data["peers"]))
    write_json(PUBLIC / "sparse-month.json", data)
