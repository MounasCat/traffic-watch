"""Build same-host V36 lookup records from reviewed public aggregates, offline."""

import argparse
from pathlib import Path

from .cn_history import registry
from .cn_verified import INPUT as COUNTERS
from .io import write_json
from .signal_sources import PUBLIC, STUDIES, load
from .small_blind import prior_signals
from .small_capacity import estimator, panel
from .small_public import display
from .small_snapshot import load_snapshot, validate_snapshot

INPUT = STUDIES / "small-snapshot.json"
OUTPUT = PUBLIC / "small-sites.json"


def excluded():
    # An older public example keeps its historical model and record. Do not
    # substitute new structure for old measurements, signal tiers or aliases.
    known = registry() | load(COUNTERS)["sites"]
    seen = {h for site in known.values() for h in site["source"]}
    seen.update(load(STUDIES / "cn-followup.json")["sites"])
    seen.update(load(STUDIES / "cn-transfer.json")["sites"])
    seen.add(load(PUBLIC / "playlist-utc.json")["canonicalHost"])
    seen.update(load(PUBLIC / "sitemap-examples.json"))
    seen.update(load(PUBLIC / "prior-month.json"))
    seen.update(load(PUBLIC / "dap.json")["hosts"])
    seen.update(load(PUBLIC / "portal-months.json"))
    seen.update(load(PUBLIC / "publisher-months.json"))
    seen.update(load(PUBLIC / "publisher-series.json"))
    seen.update(load(PUBLIC / "monthly-history.json")["projects"])
    for row in load(PUBLIC / "sectors.json")["published"]:
        seen.update(row["domains"])
    return prior_signals() | {h.removeprefix("www.") for h in seen}


def build(data, *, cache=None):
    counts = validate_snapshot(data, cache, excluded=excluded())
    _, _, pool = panel()
    # Every page in this reviewed directory has a feed or archive. One set
    # of fits serves the entire snapshot, including the deleted-peer bands.
    models = {False: estimator(pool, False)}
    output = {}
    for host, row in sorted(data["sites"].items()):
        home, sitemap = row["home"], row["map"]
        forecast = display(host, home, sitemap, pool, models=models)
        output[host] = {
            "capturedAt": row["capturedAt"],
            **({"stress": forecast["stress"]} if "stress" in forecast else {}),
            "sitemapUrl": sitemap["documents"][0]["url"] if sitemap else None,
            **{
                k: forecast[k]
                for k in (
                    "estimate",
                    "low",
                    "high",
                    "links",
                    "datedDays",
                    "archive",
                    "pages",
                    "daysSince",
                    "sites",
                    "caution",
                )
            },
        }
    return output, counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Optional SHA-256 evidence directory")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rows, counts = build(load_snapshot(INPUT), cache=args.cache)
    if args.check:
        if rows != load(OUTPUT):
            parser.error("Outdated small-site snapshot")
    else:
        write_json(OUTPUT, rows)
    print(counts)
