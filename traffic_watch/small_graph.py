"""Offline ablation of Common Crawl host ranks on known development sites.

The live estimator never downloads the graph and never treats a missing rank
as zero traffic. Replaying the comparison uses only the handful of matches.
"""

import argparse
import gzip
from hashlib import file_digest
from math import log1p
from pathlib import Path

from . import small_capacity, small_v36
from .cn_verified import point_metrics
from .io import write_json
from .signal_sources import STUDIES, load
from .small_site import MONTH, fit, training

EDITION = "cc-main-2026-aug-sep-oct"
URL = f"https://data.commoncrawl.org/projects/hyperlinkgraph/{EDITION}/host/{EDITION}-host-ranks.txt.gz"
SHA = "511c1a956ac914913f96e0256486f4ac1ac0f24ed49b4b85a9b67b44707b5a5d"
COUNT = 242_809_947
RESULTS = STUDIES / "small-graph.json"


def read_file(path, hosts):
    """Stream only exact reversed hostname matches. Do not merge www with apex."""
    with path.open("rb") as source:
        if file_digest(source, "sha256").hexdigest() != SHA:
            raise ValueError("Changed Common Crawl host archive")
    targets = {b".".join(h.encode().split(b".")[::-1]): h for h in hosts}
    ranks = {}
    with gzip.open(path) as stream:
        if stream.readline().split() != [
            b"#harmonicc_pos",
            b"#harmonicc_val",
            b"#pr_pos",
            b"#pr_val",
            b"#host_rev",
        ]:
            raise ValueError("Unexpected graph columns")
        count = 0
        for count, line in enumerate(stream, 1):
            prefix, name = line.rstrip(b"\n").rsplit(b"\t", 1)
            if name in targets:
                h = targets[name]
                fields = prefix.split(b"\t")
                if h in ranks or int(fields[0]) != count:
                    raise ValueError("Repeated or unordered host")
                ranks[h] = [count, int(fields[2])]
    if count != COUNT:
        raise ValueError("Incomplete graph")
    return ranks


def replay(ranks):
    homes, sites, _ = small_capacity.panel()
    if set(ranks) - homes.keys() or any(
        len(pair) != 2 or any(type(v) is not int or not 1 <= v <= COUNT for v in pair)
        for pair in ranks.values()
    ):
        raise ValueError("Unexpected host or rank")
    _, _, earlier = small_v36.panel()
    trials = {
        "none": (),
        "harmonic": (0,),
        "pageRank": (1,),
        "both": (0, 1),
    }
    checks = {}
    for rule, fields in trials.items():
        # Add rank columns only. Keep the first V36 target transform, group
        # assignment, fitting procedure and domain splits identical.
        def features(home, sitemap=None, indices=fields):
            landing, values = small_v36.features(home, sitemap)
            pair = home["ranks"]
            return landing, values + [log1p(1e8 / pair[i]) if pair else None for i in indices]

        enriched = {h: dict(home, ranks=ranks.get(h)) for h, home in homes.items()}
        pool = training(enriched, sites, features=features)
        november, previous, reused = [], [], []
        for host, home in enriched.items():
            site = sites[host]
            group, x = features(home, site.get("map"))
            peers = {
                h: p
                for h, p in pool.items()
                if p.landing == group and h.removeprefix("www.") != host.removeprefix("www.")
            }
            model = fit(list(peers.values()))
            point = round(model.predict(x))
            for month, obs in site["months"].items():
                row = dict(host=host, month=month, estimate=point, actual=obs["pageviews"])
                if month == MONTH:
                    november.append(row)
                    if host not in earlier:
                        ref = fit([v for h, v in peers.items() if h in earlier])
                        reused.append(dict(row, estimate=round(ref.predict(x))))
                else:
                    previous.append(row)
        checks[rule] = {
            key: point_metrics(group, "estimate")
            | {
                "atLeast3": sum(
                    max(r["estimate"], r["actual"]) >= 3 * min(r["estimate"], r["actual"])
                    for r in group
                )
            }
            for key, group in (("november", november), ("earlier", previous), ("reused", reused))
        }
    return dict(
        source=URL,
        sha256=SHA,
        rows=COUNT,
        columns=["harmonic", "pageRank"],
        ranks=dict(sorted(ranks.items())),
        checks=checks,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Original .txt.gz archive, roughly 4.8 GB")
    args = parser.parse_args()
    if args.archive:
        names = small_capacity.panel()[0]
        observed = read_file(args.archive, names)
        write_json(RESULTS, replay(observed))
    data = load(RESULTS)
    if replay(data["ranks"]) != data:
        parser.error("Rank comparison does not reproduce")
    print(data["checks"])
