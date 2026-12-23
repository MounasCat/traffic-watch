"""Public benchmark rows. Keep the later repair distinct from every frozen prediction."""

import argparse

from . import cn_second_lock, small_current
from .io import write_json
from .signal_sources import PUBLIC, load
from .sitemap_month import homepage
from .small_site import MONTH

OUTPUT = PUBLIC / "small-benchmark.json"


def build():
    replayed = {r["host"]: r for r in load(small_current.RESULTS)["rows"]}
    revised = {r["host"]: r for r in load(cn_second_lock.RESULTS)["rows"] if r["month"] == MONTH}
    confirmed = {
        r["host"]: r["monthlyPv"]
        for group in ("cn-followup", "cn-transfer")
        for r in load(PUBLIC / (group + ".json"))["rows"]
        if r["period"] == MONTH and r["hosts"] == [r["host"]]
    }
    rows = []
    for row, site in small_current.primary():
        host = row["host"]
        if homepage(host) != host or len(site["source"]) != 1:
            raise ValueError("Invalid host")
        latest = replayed[host]
        if row["actual"] != confirmed[host] or latest["actual"] != confirmed[host]:
            raise ValueError("Chart must agree with the site's monthly record")
        if latest["first"] != row["v36"] or latest["filing"] != row["filing"]:
            raise ValueError("Inconsistent frozen cohort")
        second = revised.get(host, {})
        rows.append(
            {
                "host": host,
                "filing": row["filing"],
                "actual": row["actual"],
                "structure": row["v36"],
                "revised": second.get("capacity"),
                "automatic": second.get("automaticCapacity"),
                "automaticMethod": second.get("method"),
                "latest": second.get("latestLocked"),
                "latestMethod": second.get("latestMethod"),
                "replay": latest["estimate"],
                "method": latest["method"],
                "route": latest["route"],
            }
        )
    if replayed.keys() != {r["host"] for r in rows}:
        raise ValueError("Missing benchmark rows")
    return sorted(rows, key=lambda row: row["host"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rows = build()
    if args.check:
        if rows != load(OUTPUT):
            parser.error("Outdated public benchmark")
    else:
        write_json(OUTPUT, rows)
    print(len(rows), "sites,", sum(r["filing"] for r in rows), "with a visible filing")
