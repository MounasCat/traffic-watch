"""How often do sitemap and homepage estimates disagree on known sites?"""

import argparse
from math import isqrt
from pathlib import Path

from . import cold_pairs, cold_reference, cold_replay, cold_start
from .cn_verified import point_metrics
from .signal_sources import STUDIES, load
from .sitemap_scope import Scope
from .small_public import display
from .small_snapshot import _read, extract_site


def contrast(primary, reduced):
    """Hypothetical mixtures. No outcome is available to the decision rule."""
    if primary is None or reduced is None:
        return dict(primary=primary, both=primary, shifted=primary, largeShift=None)
    large = 5 * max(primary, reduced) >= 9 * min(primary, reduced)
    # Nearest integer geometric mean, without a floating-point boundary.
    product = primary * reduced
    floor = isqrt(product)
    center = floor + (product > floor * (floor + 1))
    return dict(
        primary=primary, both=center, shifted=center if large else primary, largeShift=large
    )


def summarize(rows):
    if len({r["host"] for r in rows}) != len(rows):
        raise ValueError("Repeated site within a comparison")
    return {
        "comparable": sum(r["largeShift"] is not None for r in rows),
        "largeShifts": sum(r["largeShift"] is True for r in rows),
        **{method: point_metrics(rows, method) for method in ("primary", "both", "shifted")},
    }


def replay():
    """Keep the original folds, along with missing maps and abstentions."""
    baseline = load(cold_replay.RESULTS)
    data = {
        host: (source, home, snapshot)
        for host, source, home, snapshot, *_ in cold_replay.previous_sites()
    }
    comparisons = {}
    for panel, rows in baseline["rows"].items():
        paired = []
        for row in rows:
            host = row["host"]
            source, home, snapshot = data[host]
            if source != row["source"]:
                raise ValueError("Unmatched calibration fold")
            primary = row["estimate"]
            reduced = None
            if primary and snapshot and home["links"] and (home["datedDays"] or home["archive"]):
                excluded = (
                    [h for h, case in data.items() if case[0] == source]
                    if panel == "source"
                    else []
                )
                pool = cold_reference.peers(host, exclude=excluded)
                if display(host, home, snapshot, pool)["estimate"] != primary:
                    raise ValueError("Changed original estimate")
                reduced = display(host, home, None, pool)["estimate"]
            paired.append(dict(host=host, actual=row["actual"], **contrast(primary, reduced)))
        comparisons[panel] = paired
    for panel in ("site", "source"):
        comparisons[panel + "WithTransfer"] = comparisons[panel] + comparisons["transfer"]
    return {key: summarize(values) for key, values in comparisons.items()}


def retrospective_maps(cache):
    """Optional collector check after the report was opened. Never score it as blind."""
    held = cold_pairs.locks()
    page = load(STUDIES / "cold-publisher-01.json")["coverage"]
    host = page["host"]
    original = held[host]["site"]
    files = {s["url"]: _read(cache, s["sha256"]) for s in page["sitemaps"]}
    raw = _read(cache, original["home"]["homeSha256"])
    site = extract_site(host, raw, files, original["capturedAt"], scope=Scope.CMS)
    if site["home"] != original["home"] or site["map"]["pages"] != page["uniqueUrls"]:
        raise ValueError("Changed homepage or index coverage")
    with_maps = cold_start.forecast(host, site, scope=Scope.CMS)
    pair = cold_start.map_sensitivity(host, site, with_maps)
    if pair["homepageEstimate"] != held[host]["primary"]["estimate"]:
        raise ValueError("The original lock was not recovered")
    return dict(host=host, pages=site["map"]["pages"], withMaps=with_maps["estimate"], **pair)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache", type=Path, help="Optional folder with the publisher's original sitemap files"
    )
    args = parser.parse_args()
    for key, report in replay().items():
        scores = {
            m: (report[m]["hits"], report[m]["eligible"], report[m]["median"], report[m]["p90"])
            for m in ("primary", "both", "shifted")
        }
        print(key, report["largeShifts"], "of", report["comparable"], scores)
    if args.cache:
        print("Retrospective only", retrospective_maps(args.cache))
