"""Measure the limits of reusing one URL estimate across different months.

All observations are historical. We reuse the V40 domain exclusion and transfer
panels verbatim. Thinking of each calendar as a new site would overstate sample
size and let hosts with longer archives dominate the comparison.
"""

import argparse
import calendar
import json
from fractions import Fraction
from hashlib import sha256
from statistics import mean

from . import cn_verified, cold_activity_study, cold_pairs, cold_reference, cold_replay, week_replay
from .io import write_json
from .signal_sources import PUBLIC, load

BASE = "2026-11"
MONTHS = ("2025-11", "2025-12", *(f"2026-{i:02d}" for i in range(1, 12)))
DAYS = {m: calendar.monthrange(*map(int, m.split("-")))[1] for m in MONTHS}
GROUPS = {"development": ("site", 36), "transfer": ("transfer", 9)}
MODELS = {
    "V37": (
        cold_replay.RESULTS,
        "rows",
        "cd2d8e1fd7cd087cbfa411f6cbfe56eb5d28f7ba4165fbd5871e121e9bff8930",
    ),
    "V38": (
        cold_pairs.RESULTS,
        "challengerRows",
        "1cb4225339182868d881f51dbdcec9adbbe938b52e6de49496381ffd06d304d1",
    ),
    "V40": (
        cold_activity_study.REPLAY,
        "rows",
        "df573c6fb1b1d1b6c9ad90f8a7badf19f1227e758f48e279d6eddc85cbadf877",
    ),
}


def frozen():
    """Read one prediction per hostname and version, rejecting panel drift."""
    sites = {}
    for version, (path, key, digest) in MODELS.items():
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Changed {version} predictions")
        data = load(path)
        if data["month"] != BASE:
            raise ValueError("Wrong forecast month")
        for group, (panel, size) in GROUPS.items():
            rows = data[key][panel]
            if len(rows) != size or len({r["host"] for r in rows}) != size:
                raise ValueError("Wrong sample size or a repeated hostname")
            for row in rows:
                host = row["host"]
                info = (group, row["filing"], row["actual"])
                old, points = sites.setdefault(host, (info, {}))
                if old != info or version in points:
                    raise ValueError("Cannot pair forecasts")
                points[version] = row["estimate"]
    for host, ((group, _, _), points) in sites.items():
        expected = 35 if group == "development" else 36
        peers = cold_reference.peers(host)
        if (
            points.keys() != MODELS.keys()
            or len(peers) != expected
            or any(cold_reference.boundary(host) == cold_reference.boundary(h) for h in peers)
        ):
            raise ValueError("Unmatched host or contaminated peer pool")
    return sites


def scale(point, days):
    """Round the displayed November integer just once. Exact halves go to even."""
    return None if point is None else round(Fraction(point * days, DAYS[BASE]))


def hit(point, observed):
    """Count a missing forecast as a miss, and reject an exact 1.8× tie."""
    return point is not None and 5 * max(point, observed) < 9 * min(point, observed)


def observed_rows():
    # The existing verifier checks the eight file digests, tracker identity,
    # hostname, Shanghai boundaries and equality of daily and monthly sums.
    sites = frozen()
    public = week_replay.published()
    rows = []
    for host, ((group, filing, base), points) in sorted(sites.items()):
        source = public[host]
        if filing != source["filing"] or sum(source["days"][BASE]) != base:
            raise ValueError("Inconsistent label or filing indicator")
        for month, counts in sorted(source["days"].items()):
            if (
                month not in DAYS
                or len(counts) != DAYS[month]
                or any(type(v) is not int or v <= 0 for v in counts)
            ):
                raise ValueError("Unexpected or incomplete calendar")
            rows.append(
                dict(
                    group=group,
                    host=host,
                    filing=filing,
                    month=month,
                    actual=sum(counts),
                    **{v: scale(point, DAYS[month]) for v, point in points.items()},
                )
            )
    return rows


def static_ceiling(sequence):
    """An optimistic upper bound on hits from a single constant daily rate.

    The inclusive integers lo..hi satisfy the two strict error inequalities.
    Expand the range by half a PV on both ends before dividing by days. This
    admits every nearest-integer convention, even incompatible tie choices.
    A maximum overlap of closed intervals occurs at some left endpoint.
    """
    ranges = []
    for row in sequence:
        actual = row["actual"]
        if type(actual) is not int or actual <= 0:
            raise ValueError("Expected positive monthly PV")
        lo = 5 * actual // 9 + 1
        hi = (9 * actual - 1) // 5
        denom = 2 * DAYS[row["month"]]
        ranges.append((Fraction(2 * lo - 1, denom), Fraction(2 * hi + 1, denom)))
    return max((sum(lo <= x <= hi for lo, hi in ranges) for x, _ in ranges), default=0)


def earlier(rows):
    prior = [r for r in rows if r["month"] != BASE]
    by_host = {}
    for r in prior:
        by_host.setdefault(r["host"], []).append(r)
    metrics = {}
    for version in MODELS:
        scores = {
            host: sum(hit(r[version], r["actual"]) for r in seq) for host, seq in by_host.items()
        }
        # A host with ten observations gets the same weight as one with one.
        balanced = mean(n / len(by_host[h]) for h, n in scores.items()) if scores else None
        metrics[version] = dict(
            hits=sum(scores.values()),
            meanHostHitRate=round(balanced, 6) if balanced is not None else None,
        )
    return dict(hosts=len(by_host), hostMonths=len(prior), models=metrics)


def summary(rows):
    if len({(r["host"], r["month"]) for r in rows}) != len(rows):
        raise ValueError("Duplicate host month")
    per_host = {}
    for row in rows:
        per_host.setdefault(row["host"], []).append(row)
    bounds = {}
    for host, seq in per_host.items():
        ceiling = static_ceiling(seq)
        if any(sum(hit(r[v], r["actual"]) for r in seq) > ceiling for v in MODELS):
            raise ValueError("Reported hits exceed the constant-rate bound")
        if ceiling < len(seq):
            bounds[host] = dict(months=len(seq), maxHits=ceiling)

    monthly = {}
    for month in MONTHS:
        part = [r for r in rows if r["month"] == month]
        monthly[month] = {v: cn_verified.point_metrics(part, v) for v in MODELS}
    return dict(
        hosts=len(per_host),
        hostMonths=len(rows),
        missing=len(per_host) * len(MONTHS) - len(rows),
        multipleMonths=sum(len(s) > 1 for s in per_host.values()),
        staticLimits=bounds,
        beforeNovember=earlier(rows),
        byMonth=monthly,
    )


def report(rows):
    result = dict(
        calendar="Asia/Shanghai",
        base=BASE,
        first=MONTHS[0],
        purpose="Retrospective sensitivity on fixed hosts. Earlier observations are correlated.",
        sourcePanelsSha256=week_replay.PANEL_DIGEST,
    )
    for group in GROUPS:
        part = [r for r in rows if r["group"] == group]
        result[group] = dict(all=summary(part), filing=summary([r for r in part if r["filing"]]))
    return result


def web_sample(rows):
    """Return only repeated public hosts and aggregate PV, without dashboard identifiers."""
    if len({(r["host"], r["month"]) for r in rows}) != len(rows):
        raise ValueError("Duplicate host month")
    grouped = {}
    for row in rows:
        grouped.setdefault(row["host"], {})[row["month"]] = row
    repeated = []
    for host, records in sorted(grouped.items()):
        if len(records) < 2:
            continue
        anchor = records[BASE]
        if any(anchor[key] is None for key in ("V37", "V40")):
            raise ValueError("A repeated host lacks a forecast")
        repeated.append(
            dict(
                host=host,
                filing=anchor["filing"],
                transfer=anchor["group"] == "transfer",
                primary=anchor["V37"],
                activity=anchor["V40"],
                months=[records[m]["actual"] if m in records else None for m in MONTHS],
            )
        )
    return dict(months=list(MONTHS), sites=repeated)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", action="store_true", help="Include exact host-month observations")
    parser.add_argument("--web", action="store_true", help="Refresh the public month comparison")
    args = parser.parse_args()
    rows = observed_rows()
    if args.web:
        write_json(PUBLIC / "cold-calendar.json", web_sample(rows))
        if not args.rows:
            return
    result = report(rows)
    if args.rows:
        result["observations"] = rows
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
