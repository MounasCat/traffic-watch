"""Replay the V32 market model against the V31 point estimates on identical folds."""

import argparse
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from . import lean_study, market, market_dns
from .io import write_json
from .lean_archive import load_rows
from .lean_study import records, report
from .reach import SEED
from .signal_sources import PUBLIC, ROOT, STUDIES, load

RESULTS = STUDIES / "market-results.json"
MODEL = PUBLIC / "market-model.json"
SUMMARY = PUBLIC / "market-summary.json"
FIXTURE = ROOT / "live/test/fixtures/market.json"


def reference(rows):
    """Fail on changed labels, folds, eligibility or baseline predictions."""
    original = load(lean_study.RESULTS)["trials"]["month"]
    for row, old in zip(rows, original, strict=True):
        if (
            any(row[k] != old[k] for k in ("domain", "actual", "fold", "route", "displayed"))
            or not np.isclose(row["baseline"], old["estimate"], rtol=1e-10)
            or (row["displayed"] and not np.isclose(row["oldPage"], old["page"], rtol=1e-10))
        ):
            raise ValueError("Previous point, target or support changed")
    return {row["domain"]: row["baseline"] for row in original}


def build(dns_cache=None):
    groups, raw = market.snapshot()
    sites = groups["fr"]
    x = np.stack([raw(s.domain) for s in sites])
    y = np.log([s.pv for s in sites])
    primary = market.compare(x, y)
    rows = records(sites, y, primary)
    original = reference(rows)
    pro = np.array([s.group == "pro" for s in sites])
    professional = records(
        [s for s in sites if s.group == "pro"],
        y[pro],
        market.evaluate(x[~pro], y[~pro], x[pro], SEED, 0),
    )
    other = groups["us"]
    transfer = records(
        other,
        np.log([s.pv for s in other]),
        market.evaluate(x, y, np.stack([raw(s.domain) for s in other]), SEED, 0),
    )
    archive = load_rows()
    replay = lean_study.historical(rows, archive)
    # Keep all verified months, including repeated domains, in a separate
    # stress test. Their PV never enters model selection within a fold.
    by_host = {row["domain"]: row for row in rows}
    older = [by_host[r["domain"]] | {"actual": r["pv"]} for r in archive if r["verified"]]
    checks = dict(
        lean=report(rows, True),
        lean_all=report(rows),
        lean_pro=report(professional),
        lean_transfer=report(transfer),
        lean_oct=replay["2026-10-verified"]["all"],
    )
    panels = lean_study.paired(rows, original=original)
    curve = lean_study.learning_curve(sites, x, y, primary, estimator=market)
    model, parity = market.export_model(x, y, sites, raw)
    ranks = (
        market_dns.collect(sites, dns_cache)
        if dns_cache is not None
        else load(RESULTS)["dns"]["ranks"]
    )
    dns = market_dns.evaluate(sites, x[:, :-1], y, ranks)
    return {
        RESULTS: dict(
            dns=dns,
            checks=checks,
            verified=report(older),
            archive=replay,
            panels=panels,
            curve=curve,
            trials=dict(month=rows, professional=professional, transfer=transfer),
        ),
        SUMMARY: dict(**checks, paired=panels["both"], sizes=lean_study.summarize_curve(curve)),
        MODEL: model,
        FIXTURE: parity,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Replay the tracked scorecards")
    parser.add_argument(
        "--dns-cache",
        type=Path,
        help="Rebuild the optional DNS panel from pinned ZIPs, downloading missing ones",
    )
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        artifacts = build(args.dns_cache)
    for path, result in artifacts.items():
        if args.check:
            check(result, load(path))
        else:
            write_json(path, result)
    for label, item in artifacts[RESULTS]["checks"].items():
        print(label, item["count"], item["target"], item["current"], item["coverage"])


def check(actual, expected):
    """Allow only floating-point library noise, never reordered rows or changed counts."""
    if isinstance(expected, dict):
        if actual.keys() != expected.keys():
            raise ValueError("Changed artifact fields")
        for key, value in expected.items():
            check(actual[key], value)
    elif isinstance(expected, list):
        for x, y in zip(actual, expected, strict=True):
            check(x, y)
    elif type(expected) is float:
        if not np.isclose(actual, expected, atol=1e-10, rtol=1e-9):
            raise ValueError("Model replay differs from the saved result")
    elif actual != expected or type(actual) is not type(expected):
        raise ValueError("Unexpected value in model replay")


if __name__ == "__main__":
    main()
