"""Prepare monthly reports with explicit boundaries outside the Umami panel."""

import argparse

from . import (
    cuger_months,
    fangtuo,
    nextfield,
    pgsty_months,
    plausible_months,
    statcounter_projects,
    yifan,
)
from .io import write_json
from .signal_sources import PUBLIC, load

OUTPUT = PUBLIC / "publisher-series.json"


def build():
    # The publisher releases GA4 totals per hostname. Do not interpolate gaps,
    # add streams together or combine hosts sharing the same parent domain.
    archive = load(pgsty_months.INPUT)
    series = {}
    for host, row in sorted(pgsty_months.validate(archive).items()):
        series[host] = {
            "provider": "PGSTY · GA4",
            "scope": "publisher-host",
            "catalog": archive["source"]["archive"],
            "timeZone": None,
            "attribution": (
                "PGSTY · GA4 screenPageViews · CC BY 4.0. "
                "Selected complete calendar months and regrouped by hostname."
            ),
            "terms": archive["licenseUrl"],
            "months": {m: part["pageviews"] for m, part in sorted(row["months"].items())},
        }
    zone = nextfield.public_result(load(nextfield.DATA))
    if zone["host"] in series:
        raise ValueError("A zone and a hostname cannot share a series")
    series[zone["host"]] = {
        "provider": "Nextfield · Cloudflare",
        "scope": "edge-zone",
        "catalog": zone["source"],
        "timeZone": zone["timezone"],
        "months": {m: part[nextfield.METRIC] for m, part in zone["months"].items()},
    }
    baidu = load(cuger_months.RESULTS)
    cuger_months.validate(
        {
            key: {"actual": row["actual"], "daily": row["daily"]}
            for key, row in baidu["months"].items()
        }
    )
    series[cuger_months.HOST] = {
        "provider": "CUGER · Baidu Tongji",
        "scope": "publisher-property",
        "catalog": cuger_months.PANEL,
        "timeZone": None,
        "months": {k: r["actual"] for k, r in baidu["months"].items()},
    }
    for host, property_ in plausible_months.build()["sites"].items():
        if host in series or property_["imports"]:
            raise ValueError("Expected a new native reporting property")
        series[host] = {
            "provider": "Plausible",
            "scope": "publisher-property",
            "catalog": property_["source"],
            "timeZone": property_["timezone"],
            "months": {k: r["pageviews"] for k, r in property_["months"].items()},
        }
    for publisher in (fangtuo, yifan):
        if publisher.HOST in series:
            raise ValueError("Duplicate publisher property")
        series[publisher.HOST], _ = publisher.build()
    projects, _ = statcounter_projects.build()
    if series.keys() & projects.keys():
        raise ValueError("Ambiguous public project address")
    return series | projects


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    series = build()
    if args.check:
        if load(OUTPUT) != series:
            parser.error("Outdated publisher series")
    else:
        write_json(OUTPUT, series)
    print(len(series), "reporting units,", sum(len(v["months"]) for v in series.values()), "months")
