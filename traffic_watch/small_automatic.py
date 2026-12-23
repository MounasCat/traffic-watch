"""Commit prior-only forecasts for a held-out URL before opening its target month.

The full-month panels and the incomplete signals remain separate. The only
responses eligible for a prior here are the exact October aggregate and
daily series, with a discovery path that the CLI could follow from the URL.
"""

import argparse
from pathlib import Path

from . import cn_discovery, partial_prior, previous_month
from .cn_months import TZ, read_aggregates, verify_raw
from .io import json_bytes
from .previous_month import BEFORE, CURRENT
from .signal_sources import load
from .small_lock import freeze

ROUTES = ("home", "linked", "repository")
STRUCTURAL = ("v36", "capacity")


def project(host, stats, daily):
    """Use the full-month rule first. Never turn an invalid response into a label."""
    try:
        days = verify_raw(BEFORE, stats, daily)["days"]
    except ValueError:
        bins = partial_prior.parse(stats, daily)
        days = [bins.get(i) for i in range(1, 32)]
        try:
            estimate = partial_prior.forecast(host, stats, daily, "")["estimate"]
        except ValueError:
            return "insufficient", days, None
        return "partial-weekday", days, estimate
    return "prior-weekday", days, previous_month.project(days)


def options(structural, value):
    return {
        rule: value if value is not None else (structural[rule] or {}).get("estimate")
        for rule in STRUCTURAL
    }


def collect(host, site, fixed, documents, prior, evidence, *, components=False, hosted=False):
    if hosted and not components:
        raise ValueError("Hosted discovery requires component parsing")
    route = cn_discovery.route(host, site, documents, components=components, hosted=hosted)
    row = dict(route=route, method="home-structure", responses=None, point=None)
    if components:
        row["components"] = True
    if hosted:
        row["hosted"] = True
    if route in ROUTES and prior:
        if set(prior) != {"stats", "daily"} or any(
            set(ref) != {"url", "sha256"} for ref in prior.values()
        ):
            raise ValueError("Unexpected prior response fields")
        raw = read_aggregates(site, host, BEFORE, prior, evidence)
        try:
            method, days, point = project(host, *raw)
        except (ValueError, KeyError, TypeError):
            # Unreconciled months are represented by a reason and their
            # response hashes. Never import their day counts into the model.
            row.update(method="unreconciled", responses=prior)
        else:
            row.update(method=method, responses=prior, days=days, point=point)
    row["forecasts"] = options(fixed, row["point"])
    return row


def lock(inputs, documents, priors, evidence, *, components=False, hosted=False):
    if (
        set(priors) != {"month", "timezone", "sites"}
        or priors["month"] != BEFORE
        or priors["timezone"] != TZ.key
        or priors["sites"].keys() != inputs["sites"].keys()
    ):
        raise ValueError("Expected the same hosts and only October in Asia/Shanghai")
    fixed = freeze(inputs, documents, revised=True, links=True)
    predictions = {
        h: collect(
            h,
            inputs["sites"][h],
            row,
            documents,
            priors["sites"][h],
            evidence,
            components=components,
            hosted=hosted,
        )
        for h, row in fixed["sites"].items()
    }
    return fixed, dict(month=CURRENT, prior=BEFORE, timezone=TZ.key, sites=predictions)


def verify(host, site, fixed, row, cache=None):
    """Recompute the prior from pinned evidence or the released daily projection."""
    route = row["route"]
    if route not in (*ROUTES, "unarchived", "absent", "unmatched"):
        raise ValueError("Unrecognized discovery outcome")
    if (
        cache
        and collect(
            host,
            site,
            fixed,
            cache,
            row["responses"],
            cache,
            components=row.get("components", False),
            hosted=row.get("hosted", False),
        )
        != row
    ):
        raise ValueError("Source documents disagree with locked URL forecast")
    refs = row["responses"]
    point = None
    if refs is not None:
        if route not in ROUTES:
            raise ValueError("No usable dashboard")
        read_aggregates(site, host, BEFORE, refs)
        if row["method"] != "unreconciled":
            days = row["days"]
            if len(days) != 31:
                raise ValueError("Changed calendar length")
            total = sum(v for v in days if v is not None)
            daily = [
                {"x": f"{BEFORE}-{i:02d}", "y": v} for i, v in enumerate(days, 1) if v is not None
            ]
            method, counts, point = project(host, {"pageviews": total}, {"pageviews": daily})
            if (method, counts) != (row["method"], days):
                raise ValueError("Changed prior method")
            if method == "prior-weekday" and days != site["months"][BEFORE]["hosts"][host]["days"]:
                raise ValueError("Changed full prior month")
    elif row["method"] != "home-structure":
        raise ValueError("Missing evidence for prior forecast")
    if row["point"] != point or row["forecasts"] != options(fixed, point):
        raise ValueError("Changed automatic forecast")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("manifest", "documents", "prior", "evidence", "structural", "automatic"):
        parser.add_argument(field, type=Path)
    parser.add_argument(
        "--components", action="store_true", help="Read explicit static component metadata"
    )
    parser.add_argument(
        "--hosted", action="store_true", help="Also test official Next.js Cloud installations"
    )
    args = parser.parse_args()
    if args.structural == args.automatic or args.structural.exists() or args.automatic.exists():
        parser.error("Select two different new paths")
    data = lock(
        load(args.manifest),
        args.documents,
        load(args.prior),
        args.evidence,
        components=args.components or args.hosted,
        hosted=args.hosted,
    )
    for path, report in zip((args.structural, args.automatic), data, strict=True):
        with path.open("xb") as stream:
            stream.write(json_bytes(report))
