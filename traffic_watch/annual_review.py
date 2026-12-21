"""Audit new government disclosures against frozen predictions and local growth."""

import argparse
import re
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

from .annual_growth import backtest
from .cn_reports import fetch, government, ingest
from .cn_sectors import validate
from .cn_transfer import summarize, transitions
from .domestic import YEAR, host, tier
from .io import write_json
from .peer_calibration import neighborhood
from .signal_sources import PUBLIC, ROOT, STUDIES, load

FROZEN = {
    "domestic.json": "0a59e97f7d7647b086b45c2d2cdb71556d0a1845ce6e33dd18a1d5c621f45b07",
    "portal-extension.json": "336a72bf21236fc4a932b202dad6af717939cac235d8901d9edbce5a878deb51",
}
# Municipal indexes publish reports for their districts and counties.
INDEXES = {
    "www.benxi.gov.cn": "2105",
    "www.jz.gov.cn": "2107",
    "www.ningde.gov.cn": "3509",
    "www.yl.gov.cn": "6108",
}


def review(records):
    previous = load(ROOT / "data/china/reports.json")
    for filename in ("cn-supplement.json", "cn-verification.json"):
        previous.extend(load(PUBLIC / filename))
    validate(previous + records)
    forecasts = {}
    for filename, digest in FROZEN.items():
        path = PUBLIC / filename
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Changed forecast snapshot")
        forecasts.update(load(path)["forecasts"])
    codes = (
        load(STUDIES / "directory.json")["portals"]
        | load(STUDIES / "precision-inputs.json")["directory"]["portals"]
    )
    checks = []
    for r in records:
        h = host(r)
        source = urlsplit(r["url"]).hostname
        if (
            r["kind"] != "portal"
            or r["year"] not in (YEAR - 1, YEAR)
            or not government(r["url"])
            or not re.fullmatch("[0-9a-f]{64}", r["sha256"])
            or (source != r["host"] and INDEXES.get(source) != r["site"][:4])
        ):
            raise ValueError(f"Invalid report: {h}")
        f = forecasts.get(h)
        if not f or r["year"] != YEAR:
            continue
        if f["year"] != YEAR or f["group"] != tier(r) or codes[h].ljust(6, "0") != r["site"][:6]:
            raise ValueError(f"Changed scope: {h}")
        checks.append(
            dict(
                host=h,
                name=r["name"],
                url=r["url"],
                pv=r["pv"],
                **{k: f[k] for k in ("lower", "upper", "estimate")},
            )
        )
    # Only the newly collected pairs enter this independent geographical check.
    pairs = [(r, p) for r, p, _ in transitions(records) if neighborhood(r)]
    new = backtest({YEAR: pairs}, fixed=False)
    return dict(
        total=sum(r["year"] == YEAR for r in records),
        rows=checks,
        metrics=summarize(checks, ["estimate"])["estimate"],
        covered=sum(r["lower"] <= r["pv"] <= r["upper"] for r in checks),
        growth=summarize(new, ["baseline", "estimate"]),
        growthRows=new,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache", type=Path, help="Re-fetch missing originals and verify parsed fields and SHA-256"
    )
    args = parser.parse_args()
    records = load(PUBLIC / "cn-additional.json")
    audit = review(records)
    if args.cache:
        urls = [r["url"] for r in records]
        fetch(args.cache, urls)
        if ingest(args.cache, urls) != records:
            raise ValueError("Source or parsed fields changed, review required")
    write_json(PUBLIC / "annual-review.json", audit)
    print(len(records), len(audit["rows"]), audit["metrics"], audit["growth"])
