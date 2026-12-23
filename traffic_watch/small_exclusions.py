"""Account for prelocked forecasts with no scoreable target, offline.

These rows never enter the transfer score. A counter's empty response can
reconcile arithmetically while failing to document even a single calendar day.
"""

import argparse
import json
from datetime import timedelta
from hashlib import sha1, sha256
from pathlib import Path

from lxml import html

from . import cn_second_lock, pgsty_transfer, small_automatic
from .cn_external import read_source
from .cn_months import TZ, period, read_aggregates
from .io import json_bytes, write_json
from .previous_month import BEFORE, CURRENT
from .signal_sources import STUDIES, load
from .small_site import AS_OF

OUTPUT = STUDIES / "small-exclusions.json"
# Add only distinct, unscorable locked sites. Keep the original forecast files intact.
BATCHES = {
    "14": {
        "host": "blog.temperaturetw.top",
        "commit": "c13d89249b52fce3e15b3e95e5369e05314c06ff",
        "locks": {
            "lock": "fffc243752b00c7c6279d75b623293a8c683d77ba334b52b00bf021a9dc2b393",
            "automatic": "4eed69957251855f7f4ad361d832e358feb3583dc84ca8a9d7a79cc0d085d256",
            "components": "de6c0a82f64a2a8e5400d2d114f153ec71df30644043608f502a3f3d2dfb5836",
        },
        "manifests": {
            "region-blind": "2cd315526f2215d761a2f0944981648645b7f8bf766c6932d6429ea97bfa0f3d",
            "route": "cda7b11d50b08d4fa1ecc7d32170225c736cb20bfe3f3a37444772f949c8fb31",
            "prior": "b7cc7ba735426e90ae02d9bb393921ada001204d98114c0cb25a88179d02c4ae",
            "target-review": "baf5a59b8587cdc46d8640468cec388500e46993dc46bda38d8de275e340583e",
        },
        "evidenceSha256": "51f8d2a0abe5793ae86e906d8e10198aa9d003b23686d5654e86d0e106331dc8",
    }
}


def pinned(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Changed lock or exclusion manifest: {path.name}")
    return json.loads(raw)


def locks(batch, spec, documents=None):
    """Recompute the structural forecast without any target or discovery evidence."""
    forecasts = {}
    for variant, digest in spec["locks"].items():
        record = pinned(STUDIES / f"small-{variant}-{batch}.json", digest)
        if set(record["sites"]) != {spec["host"]}:
            raise ValueError("Unexpected locked host set")
        if variant == "lock":
            if record["asOf"] != AS_OF.isoformat():
                raise ValueError("Changed structure cutoff")
            replayed = (
                pgsty_transfer._from_features(record["sites"])
                if documents is None
                else pgsty_transfer._from_pages(record["sites"], documents)
            )
            if replayed != record["sites"]:
                raise ValueError("Structural forecast changed")
        elif (record["month"], record["prior"], record["timezone"]) != (CURRENT, BEFORE, TZ.key):
            raise ValueError("Changed discovery months or timezone")
        forecasts[variant] = record["sites"][spec["host"]]
    return forecasts


def calendar(month, part):
    """Missing dates are distinct from explicit zeros, including for an empty series."""
    start, count = period(month)
    labels = [(start + timedelta(days=i)).date().isoformat() for i in range(count)]
    total, reported = part["rawAggregate"], part["reported"]
    if set(reported) - set(labels) or any(
        type(value) is not int or value < 0 for value in [total, *reported.values()]
    ):
        raise ValueError("Invalid month or counter value")
    missing = [label for label in labels if label not in reported]
    zero = [label for label in labels if reported.get(label) == 0]
    reconciled = total == sum(reported.values())
    reasons = []
    if missing:
        reasons.append("missing-days")
    if zero:
        reasons.append("zero-days")
    if not reconciled:
        reasons.append("aggregate-mismatch")
    return dict(
        aggregate=total,
        days=count,
        active=len(reported) - len(zero),
        observed=len(reported),
        missing=missing,
        zero=zero,
        reconciled=reconciled,
        eligible=not reasons,
        reason=reasons,
    )


def read_part(site, host, month, refs, folder):
    stats, daily = read_aggregates(site, host, month, refs, folder)
    reported = {}
    for row in daily["pageviews"]:
        label = row["x"][:10]
        if label in reported or row["x"] not in (label, label + "T00:00:00Z"):
            raise ValueError("Unexpected or duplicate daily label")
        reported[label] = row["y"]
    total = stats["pageviews"]
    return dict(
        rawAggregate=total["value"] if isinstance(total, dict) else total,
        reported=reported,
        responses={k: refs[k]["sha256"] for k in ("stats", "daily")},
    )


def layout_evidence(host, site, proof, documents):
    """Check the reviewed source binding without treating it as a discovery route."""
    [home] = site["source"][host]
    if proof["home"] != home or proof["host"] != host or home["url"] != f"https://{host}/":
        raise ValueError("Mismatched public page")
    tree = html.fromstring(read_source(home, documents), parser=html.HTMLParser(no_network=True))
    tags = tree.xpath("//script[@data-website-id=$tracker]", tracker=site["tracker"])
    if (
        len(tags) != 1
        or tags[0].get("data-auto-track") != "false"
        or site["share"] not in tree.xpath("//a/@href")
    ):
        raise ValueError("Public share or manual tracker binding changed")
    source = proof["source"]
    raw = read_source(source, documents)
    # GitHub's blob identifier is a separate provenance check from the SHA-256 pin.
    blob = sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest()
    if blob != source["blobSha"]:
        raise ValueError("Different publisher source blob")
    lines = raw.decode().splitlines()
    refs = proof["lines"]

    def span(name):
        start, end = refs[name]
        return "\n".join(lines[start - 1 : end])

    if (
        site["tracker"] not in lines[refs["install"] - 1]
        or "url: window.location.href" not in span("pageview")
        or "hooks.on('page:view'" not in span("navigation")
        or "trackUmamiPageview();" not in span("navigation")
        or "setup()" not in span("setup")
        or "trackUmamiPageview();" not in lines[refs["initial"] - 1]
    ):
        raise ValueError("Publisher tracking source does not match the reviewed lines")
    return dict(source, lines=refs)


def archived(batch, spec, frozen, cache):
    """Replay discovery twice before opening the separately archived target review."""
    base = cache / "locks" / batch

    def manifest(name):
        return pinned(base / f"{name}.json", spec["manifests"][name])

    host = spec["host"]
    inputs, prior = manifest("region-blind"), manifest("prior")
    site = inputs["sites"][host]
    if (
        inputs["timezone"] != TZ.key
        or site["targetPending"] != CURRENT
        or set(inputs["sites"]) != {host}
        or set(prior["sites"]) != {host}
        or prior["month"] != BEFORE
        or prior["timezone"] != TZ.key
    ):
        raise ValueError("Unexpected pre-lock inventory")
    docs = cache / "docs"
    layout = layout_evidence(host, site, manifest("route"), docs)
    refs = prior["sites"][host]
    for variant in ("automatic", "components"):
        replayed = small_automatic.collect(
            host,
            site,
            frozen["lock"],
            docs,
            refs,
            base / "prior-evidence",
            components=variant == "components",
        )
        if replayed != frozen[variant]:
            raise ValueError("Discovery route or fallback differs from its lock")
    previous = read_part(site, host, BEFORE, refs, base / "prior-evidence")
    review = manifest("target-review")
    if (review["host"], review["commit"], review["month"], review["timezone"]) != (
        host,
        spec["commit"],
        CURRENT,
        TZ.key,
    ):
        raise ValueError("Wrong target review")
    target = read_part(site, host, CURRENT, review["evidence"], base / "target-evidence")
    if calendar(CURRENT, target) != review["report"]:
        raise ValueError("Counter coverage differs from the target review")
    return dict(share=site["share"], layout=layout, prior=previous, target=target)


def assess(host, frozen, evidence):
    """Audit the incomplete prior separately. A manual source never replaces a lock."""
    prior, target = evidence["prior"], evidence["target"]
    before, current = calendar(BEFORE, prior), calendar(CURRENT, target)
    if current["eligible"]:
        raise ValueError("A complete target cannot be excluded from scoring here")
    stats = dict(pageviews=prior["rawAggregate"])
    daily = dict(pageviews=[dict(x=d, y=v) for d, v in prior["reported"].items()])
    try:
        method, _, point = small_automatic.project(host, stats, daily)
    except ValueError:
        method, point = "unreconciled", None
    forecasts = {k: (frozen["lock"][k] or {}).get("estimate") for k in pgsty_transfer.DESIGNS}
    pipelines = {}
    for variant in ("automatic", "components"):
        row = frozen[variant]
        if row.get("components", False) is not (variant == "components"):
            raise ValueError("Wrong discovery setting")
        if row["responses"] is None:
            small_automatic.verify(host, {}, frozen["lock"], row)
        elif (
            row["method"] != method
            or row["point"] != point
            or row["forecasts"] != small_automatic.options(frozen["lock"], point)
        ):
            raise ValueError("Discovery did not preserve the prior decision")
        pipelines[variant] = {k: row[k] for k in ("route", "method", "forecasts")}

    def summary(part, report):
        return dict(
            part,
            days=report["days"],
            observed=report["observed"],
            missingDays=len(report["missing"]),
            explicitZeros=len(report["zero"]),
            reason=report["reason"],
        )

    return dict(
        status="missing",
        actual=None,
        eligible=False,
        forecasts=forecasts,
        discovery=pipelines,
        share=evidence["share"],
        layout=evidence["layout"],
        prior=dict(summary(prior, before), method=method, point=point),
        target=summary(target, current),
    )


def build(cache=None):
    published = None
    sites = {}
    for batch, spec in BATCHES.items():
        host = spec["host"]
        if (
            batch in cn_second_lock.LOCKS
            or batch in cn_second_lock.PIPELINES
            or batch in cn_second_lock.COMPONENTS
            or host in sites
        ):
            raise ValueError("Scored batch or duplicate excluded site")
        frozen = locks(batch, spec, cache / "docs" if cache is not None else None)
        if cache is not None:
            evidence = archived(batch, spec, frozen, cache)
        else:
            if published is None:
                published = load(OUTPUT)["sites"]
            row = published[host]
            evidence = dict(share=row["share"], layout=row["layout"])
            for part in ("prior", "target"):
                evidence[part] = {
                    k: row[part][k] for k in ("rawAggregate", "reported", "responses")
                }
        raw = json.dumps(evidence, sort_keys=True, separators=(",", ":"), allow_nan=False)
        if sha256(raw.encode()).hexdigest() != spec["evidenceSha256"]:
            raise ValueError("Exclusion evidence changed")
        sites[host] = dict(
            batch=batch,
            commit=spec["commit"],
            locks=spec["locks"],
            homeSha256=frozen["lock"]["home"]["homeSha256"],
            **assess(host, frozen, evidence),
        )
    return dict(month=CURRENT, priorMonth=BEFORE, timezone=TZ.key, sites=sites)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Original docs/ and locks/ tree")
    parser.add_argument("--check", action="store_true", help="Check the exclusion register offline")
    args = parser.parse_args()
    study = build(args.cache)
    if args.check:
        if OUTPUT.read_bytes() != json_bytes(study):
            parser.error("Outdated exclusion register")
    else:
        write_json(OUTPUT, study)
    for host, site in study["sites"].items():
        print(host, site["status"], site["target"]["reason"])


if __name__ == "__main__":
    main()
