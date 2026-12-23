"""Verify frozen V36 transfer to new counters, separately from public-history forecasts."""

import argparse
from hashlib import sha256
from pathlib import Path

from . import cn_history
from .cn_external import observations, validate
from .cn_months import previous_case
from .cn_verified import INPUT as PRIOR
from .cn_verified import point_metrics, verify_script
from .io import write_json
from .signal_sources import PUBLIC, STUDIES, load
from .small_lock import freeze
from .small_site import MONTH, validate_home
from .small_v36 import panel, predict

INPUT = STUDIES / "cn-followup.json"
OUTPUT = PUBLIC / "cn-followup.json"
RESULTS = STUDIES / "cn-followup-results.json"
# Each lock was committed before the outcomes were disclosed. The source
# URLs and original-byte digests remain in the study and can be replayed.
LOCKS = {
    "01": "b97e19de0246b03d1d7aeb881a31d08e1f5336c718f697d710f1a3406d46e492",
    "02": "3c9cfb1edf548aab4ba828085a39c40bdacf39bca4f71354e626a6d9575e39ab",
    "03": "ebf4c5f0cec13889c3b76e7ea9c4a4f484b1a06fc6d1ca9d89f01090b9a1700d",
    "04": "30fdc1c67db8879042a62cfa214d34f4e093d111b89e10815d680561ca4920c3",
    "05": "5218bf25d8652030fadda2577ccc2fa4e8e8a3cf75af8d20e40355c8a52f3f90",
}
# A dashboard registered to the apex can track the www homepage. The
# filtered PV remain informative, but registration was not an exact match.
AUXILIARY = {"www.imrising.cn": "apex-registration"}


def forecasts(locks=LOCKS):
    records = {}
    for batch, digest in locks.items():
        path = STUDIES / f"small-lock-{batch}.json"
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Changed forecast lock")
        locked = load(path)
        if locked["asOf"] != "2026-11-30" or records.keys() & locked["sites"].keys():
            raise ValueError("Duplicate forecast or mixed dates")
        records.update(locked["sites"])
    return records


def verify(data, locked, cache=None, *, revised=False, earlier_only=()):
    prior = cn_history.registry() | load(PRIOR)["sites"]
    if revised:
        from . import small_capacity

        prior.update(load(INPUT)["sites"])
        _, _, candidate = small_capacity.panel()
    if any("links" in item for item in locked.values()):
        from . import small_links, small_v36

        _, _, link_pool = small_links.panel()
    sites = validate(data, prior, cache)
    if sites.keys() != locked.keys():
        raise ValueError("Must report every locked prediction")
    _, _, pool = panel()
    for host, site in sites.items():
        record = locked[host]
        if (MONTH in site["months"]) == (host in earlier_only) or any(
            m > MONTH for m in site["months"]
        ):
            raise ValueError("Missing target or post-period observation")
        ref = site["source"][host][0]
        home = record["home"]
        snapshot = site.get("map")
        validate_home(home, ref["sha256"], snapshot)
        if snapshot != record["map"]:
            raise ValueError("Unmatched map")
        if record["v36"] and record["v36"] != predict(host, home, snapshot, pool):
            raise ValueError("The training data changed after forecasting")
        if revised:
            expected = (
                small_capacity.predict(host, home, snapshot, candidate)
                if record["v34"] is not None
                else None
            )
            if record["capacity"] != expected:
                raise ValueError("Revised model differs from the published lock")
        if "links" in record:
            predicted = (
                small_v36.predict(
                    host,
                    dict(home, mix=record["mix"]),
                    snapshot,
                    link_pool,
                    rule=small_links.features,
                )
                if record["v34"] is not None
                else None
            )
            if predicted != record["links"]:
                raise ValueError("Homepage link model differs from the published lock")
        if cache is not None:
            verify_script(host, site, cache)
    if cache is not None:
        pages = {h: {k: v for k, v in s.items() if k != "months"} for h, s in sites.items()}
        for links in (False, True):
            subset = {h: s for h, s in pages.items() if ("links" in locked[h]) == links}
            if not subset:
                continue
            rebuilt = freeze({"sites": subset}, cache, revised=revised, links=links)
            if rebuilt["sites"] != {h: locked[h] for h in subset}:
                raise ValueError("Locked inputs and public documents disagree")
    return sites


def score(sites, locked, *, locks=LOCKS, auxiliary=AUXILIARY):
    rows = []
    for host, site in sorted(sites.items()):
        fixed = locked[host]
        cohort = auxiliary.get(host, "ranked" if fixed["ranked"] else "primary")
        cold = fixed["v36"] or {}
        for month, period in sorted(site["months"].items()):
            lag = previous_case(host, site, month)
            rows.append(
                dict(
                    host=host,
                    month=month,
                    cohort=cohort,
                    filing=site["filing"],
                    actual=period["pageviews"],
                    v33=(fixed["v33"] or {}).get("estimate"),
                    v34=(fixed["v34"] or {}).get("estimate"),
                    v36=cold.get("estimate"),
                    low=cold.get("low"),
                    high=cold.get("high"),
                    prior=lag["estimate"] if lag else None,
                    withPrior=lag["estimate"] if lag else cold.get("estimate"),
                )
            )
    target = [r for r in rows if r["month"] == MONTH]
    eligible = [r for r in target if r["cohort"] == "primary"]
    rolling = [r for r in rows if r["cohort"] == "primary" and r["prior"]]
    checks = dict(
        v33=point_metrics(eligible, "v33"),
        v34=point_metrics(eligible, "v34"),
        v36=point_metrics(eligible, "v36"),
        filing=point_metrics([r for r in eligible if r["filing"]], "v36"),
        auxiliary=point_metrics([r for r in target if r["cohort"] != "primary"], "v36"),
        priorOnly=point_metrics([r for r in eligible if r["prior"]], "prior"),
        withPrior=point_metrics(eligible, "withPrior"),
        rolling=point_metrics(rolling, "prior"),
    )
    checks["v36"]["inInterval"] = sum(
        r["low"] <= r["actual"] <= r["high"] for r in eligible if r["v36"]
    )
    return dict(lockSha256=locks, checks=checks, rows=rows)


def build(cache=None):
    locked = forecasts()
    sites = verify(load(INPUT), locked, cache)
    public = observations(sites)
    for row in public:
        if row["host"] == "www.imrising.cn":
            row["scopeNote"] = "面板登记裸域名。仅列出按 www 主机筛选的记录。"
    return {"rows": public}, score(sites, locked)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Optional SHA-256 evidence directory")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    public, report = build(args.cache)
    for dest, data in [(OUTPUT, public), (RESULTS, report)]:
        if args.check:
            if load(dest) != data:
                parser.error("Outdated " + dest.name)
        else:
            write_json(dest, data)
    print(report["checks"])
