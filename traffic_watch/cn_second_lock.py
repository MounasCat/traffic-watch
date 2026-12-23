"""Check the second set of V36 predictions and a separate earlier-month supplement."""

import argparse
from hashlib import sha256
from pathlib import Path

from . import cn_followup, cn_history, cn_verified, small_automatic
from .cn_external import gate, observations
from .cn_months import previous_case
from .cn_verified import point_metrics
from .io import write_json
from .signal_sources import PUBLIC, STUDIES, load
from .small_site import MONTH

INPUT = STUDIES / "cn-transfer.json"
BACKFILL = STUDIES / "cn-backfill.json"
OUTPUT = PUBLIC / "cn-transfer.json"
RESULTS = STUDIES / "cn-transfer-results.json"
LOCKS = {
    "06": "8a6f1d3db7cb9b019f9f5e7b604bf2c2f560ca74b5f3a4f45deb90bb54bef17f",
    "08": "4a4095aec40fadce29122e7933438ead85fd89413e888d6f5883efd545b1f6ff",
    "09": "550c1dc118fa8f78cc25f34eee7e8933f24998ee7722108137d6474bef843d9a",
    "10": "b6ea6a4d54919dc8eed06288884f981626a451adf27b7a1eede0c1d7e425cffa",
    "11": "a80ab7d86a821657de925855f15276d17fb7d88e2d9793585734b457e22f6d7d",
    "12": "e55e7ba1ddeaf5897e9bf3ad635c2f6796ff7d79910611ee373b6958e9b942c4",
    "13": "298cf35e1fb6327709a1353e1f8f48a4e1e49b9161c6516e92a1df40284c4f92",
    "15": "e13a0beb71a6c4950f21c52e5188096d99fe1c2a1b014c2245b1eeec9688f0d9",
    "alias-02": "21999b748847463aed07156ea444a93b855c4062260a36194f1d3b72ced5ddb7",
    "alias-03": "8dff2787e340f8a45bd38387e0a794d71dacb2c7b7e102b4a5edeed087fd135b",
    "alias-04": "ff768bd37cc72ce87401b66245e9242827bc9ac82ac672a0e6f26be23e28cd72",
    "earlier-01": "6e334c018fbd9ea5e49c5f591fecf31528194f6d09da9708b776a7957f116943",
}
PIPELINES = {
    "11": "5eb69824bc56074383c0b0d8f0f9f18f38e290a8d6530bc7db9088d37366c5ed",
    "12": "10e3bd437709b63b5bbf299ba35b7d8046ffb63d4204e5199dd902d3156124db",
    "13": "2353e8625d9c96923d92842702173b7a30d23f0c4d42ef107150ada078ff7ab8",
    "15": "071c0ce0091d6ff9bc2c00af0c4080bf4a12c2419000b4f46ed963e0e9961f79",
}
COMPONENTS = {
    "12": "9d3443597d19246f7a69fe6dc13c5a23cb562e0f964984f66d4b624e33b3c9b8",
    "13": "82ca9125ac8f22bb8a6cc32831ec2ca10374320d20df580a70e95e40011cc940",
    "15": "de4527a43c6eb8feb3e91c6f2b009e658b6be5cf17a4a7859acaeedaeb76564a",
}
HOSTED = {
    "15": "4225930475b04ff7e9a9aa632595d86b24fc04d2f6eb06a372419330d3c6ec46",
}
AUXILIARY = {
    "zhutmost.com": "mixed-language",
    "azuma.mstzuomu.space": "apex-registration",
    "www.alanwang.site": "apex-registration",
    "www.imhaoliu.com": "apex-registration",
    "weaxsey.org": "other-month",
}


def locked_automatic(sites, locked, cache, *, components=False, hosted=False):
    """Only batches locked before opening the November labels belong here."""
    result = {}
    if hosted:
        pipeline, prefix, first = HOSTED, "hosted", 15
        components = True
    elif components:
        pipeline, prefix, first = COMPONENTS, "components", 12
    else:
        pipeline, prefix, first = PIPELINES, "automatic", 11
    if {k for k in LOCKS if k.isdecimal() and int(k) >= first} != pipeline.keys():
        raise ValueError("Incomplete automatic holdout")
    for batch, digest in pipeline.items():
        path = STUDIES / f"small-{prefix}-{batch}.json"
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Changed URL pipeline lock")
        frozen = load(path)
        if (frozen["month"], frozen["prior"], frozen["timezone"]) != (
            MONTH,
            "2026-10",
            "Asia/Shanghai",
        ) or frozen["sites"].keys() != cn_followup.forecasts({batch: LOCKS[batch]}).keys():
            raise ValueError("Different months or domain set")
        for host, row in frozen["sites"].items():
            if row.get("hosted", False) is not hosted:
                raise ValueError("Unexpected hosted discovery setting")
            if row.get("components", False) is not components:
                raise ValueError("Unexpected component discovery setting")
            small_automatic.verify(host, sites[host], locked[host], row, cache)
            result[host] = row
    return result


def eligible_to_replace(rows):
    """Use the original, unrounded gate in both directions to rule out ties."""
    if any(not r["v36"] or not r["capacity"] for r in rows):
        return False
    forward = [dict(r, baseline=r["v36"], estimate=r["capacity"]) for r in rows]
    reverse = [dict(r, baseline=r["capacity"], estimate=r["v36"]) for r in rows]
    return gate(forward) and not gate(reverse)


def before_transfer():
    sites = cn_history.registry()
    for host, extra in cn_history.validate(load(cn_history.INPUT), sites).items():
        sites[host]["months"].update(extra)
    sites.update(load(cn_verified.INPUT)["sites"])
    sites.update(load(cn_followup.INPUT)["sites"])
    return sites


def backfill(cache):
    """Never add newly recovered historical counts to a frozen training panel."""
    prior = before_transfer()
    additions = cn_history.validate(load(BACKFILL), prior, cache)
    history = []
    for host, periods in additions.items():
        site = prior[host]
        extended = dict(site, months=periods | site["months"])
        for month in sorted(extended["months"]):
            if previous_case(host, site, month):
                continue
            case = previous_case(host, extended, month)
            if case:
                history.append(case)
    rows = observations({h: dict(prior[h], months=periods) for h, periods in additions.items()})
    return rows, history


def build(cache=None):
    locked = cn_followup.forecasts(LOCKS)
    earlier = {h for h, reason in AUXILIARY.items() if reason == "other-month"}
    sites = cn_followup.verify(load(INPUT), locked, cache, revised=True, earlier_only=earlier)
    automatic = locked_automatic(sites, locked, cache)
    report = cn_followup.score(sites, locked, locks=LOCKS, auxiliary=AUXILIARY)
    report["automaticSha256"] = PIPELINES
    expanded = locked_automatic(sites, locked, cache, components=True)
    report["componentsSha256"] = COMPONENTS
    hosted = locked_automatic(sites, locked, cache, hosted=True)
    report["hostedSha256"] = HOSTED
    for row in report["rows"]:
        fixed = locked[row["host"]]
        revised = fixed["capacity"] or {}
        if "links" in fixed:
            row["linkEstimate"] = (fixed["links"] or {}).get("estimate")
        row.update(
            capacity=revised.get("estimate"),
            capacityLow=revised.get("low"),
            capacityHigh=revised.get("high"),
            capacityWithPrior=row["prior"] or revised.get("estimate"),
        )
    primary = [r for r in report["rows"] if r["month"] == MONTH and r["cohort"] == "primary"]
    checks = report["checks"]
    checks["capacity"] = point_metrics(primary, "capacity")
    checks["capacity"]["inInterval"] = sum(
        r["capacityLow"] <= r["actual"] <= r["capacityHigh"] for r in primary if r["capacity"]
    )
    checks["capacityWithPrior"] = point_metrics(primary, "capacityWithPrior")
    checks["capacityFiling"] = point_metrics([r for r in primary if r["filing"]], "capacity")
    # The optional link model starts after batch 08. Use exactly the same
    # subset for its comparators, including hosts where a model abstains.
    link_subset = [r for r in primary if "linkEstimate" in r]
    checks["links"] = {
        field: point_metrics(link_subset, field) for field in ("v36", "capacity", "linkEstimate")
    }
    # Score the two precommitted fallbacks on the identical, later cohort.
    complete = [r for r in report["rows"] if r["month"] == MONTH and r["host"] in automatic]
    for row in complete:
        entry = automatic[row["host"]]
        row.update(
            route=entry["route"],
            method=entry["method"],
            automatic=entry["forecasts"]["v36"],
            automaticCapacity=entry["forecasts"]["capacity"],
        )
        if row["host"] in expanded:
            widget = expanded[row["host"]]
            row.update(
                componentRoute=widget["route"],
                componentMethod=widget["method"],
                component=widget["forecasts"]["v36"],
                componentCapacity=widget["forecasts"]["capacity"],
            )
        if row["host"] in hosted:
            cloud = hosted[row["host"]]
            row.update(
                hostedRoute=cloud["route"],
                hostedMethod=cloud["method"],
                hosted=cloud["forecasts"]["v36"],
                hostedCapacity=cloud["forecasts"]["capacity"],
            )
        # Always use the newest method registered for the batch, even
        # when an older method was closer to the eventual target.
        last = hosted.get(row["host"], expanded.get(row["host"], entry))
        row.update(
            latestLocked=last["forecasts"]["capacity"],
            latestMethod=last["method"],
            latestRoute=last["route"],
        )
    fresh = [r for r in complete if r["cohort"] == "primary"]
    fields = ("v36", "capacity", "automatic", "automaticCapacity", "component", "componentCapacity")
    for label, cohort in (("components", fresh), ("componentsWithMixed", complete)):
        subset = [r for r in cohort if r["host"] in expanded]
        checks[label] = {f: point_metrics(subset, f) for f in fields}
    checks["hosted"] = {
        key: point_metrics([r for r in fresh if r["host"] in hosted], key)
        for key in (*fields, "hosted", "hostedCapacity")
    }
    checks["latestLocked"] = point_metrics(fresh, "latestLocked")
    checks["automaticWithMixed"] = point_metrics(complete, "automatic")
    checks["automatic"] = {
        field: point_metrics(fresh, field)
        for field in ("v36", "capacity", "prior", "automatic", "automaticCapacity")
    }
    checks["automaticFiling"] = point_metrics([r for r in fresh if r["filing"]], "automatic")
    checks["replace"] = eligible_to_replace(primary)
    older, history = backfill(cache)
    checks["newEarlierPairs"] = point_metrics(history, "estimate")
    report["earlierPairs"] = history
    rows = observations(sites) + older
    for row in rows:
        if AUXILIARY.get(row["host"]) == "apex-registration":
            row["scopeNote"] = "面板登记的是根域。此处只计所示主机，未合并其他域名。"
    if len({(r["host"], r["period"]) for r in rows}) != len(rows):
        raise ValueError("An observation was counted twice")
    return {"rows": rows}, report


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
