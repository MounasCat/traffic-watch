"""Reconcile public counters and score the V34 forecasts committed before unblinding."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import numpy as np
from lxml import html

from . import cn_history
from .cn_external import observations, read_source, validate
from .cn_months import previous_case
from .io import write_json
from .signal_sources import PUBLIC, STUDIES, load
from .small_blind import freeze, prior_signals
from .small_replay import calibration, predict
from .small_site import MONTH, validate_home

INPUT = STUDIES / "cn-verified.json"
LOCK = STUDIES / "small-blind1.json"
RESULTS = STUDIES / "cn-verified-results.json"
OUTPUT = PUBLIC / "cn-verified.json"
LOCK_SHA = "dc0fa9bcae22e8ffae1d7fd5cdc55923a0a407d70d6c1d00a5daf92aef59fb25"

# These evaluation-only exclusions were fixed before reading any totals.
# The independent trackers still qualify as sources for exact-host lookups.
SUPPLEMENT = {
    "lruihao.cn": "ranked",
    "seasir.top": "shared-parent",
    "zhoukanglei.github.io": "english",
    "blog.fqzlr.top": "other-month",
    "blog.z2m.store": "other-month",
}


def verify_script(host: str, site: dict, cache: Path) -> None:
    """Match the installation, not just an owner's link to someone else's statistics."""
    ref = site["source"][host][0]
    tree = html.document_fromstring(
        read_source(ref, cache), parser=html.HTMLParser(no_network=True)
    )
    root = ref["url"]
    authority = urlsplit(site["share"]).netloc
    for canonical in tree.xpath('//link[@rel="canonical"]/@href'):
        domain = urlsplit(urljoin(root, canonical)).netloc
        if domain.removeprefix("www.") != host.removeprefix("www."):
            raise ValueError("Unmatched canonical homepage")
    for script in tree.xpath("//script[@data-website-id=$id][@src]", id=site["tracker"]):
        src = urlsplit(urljoin(root, script.get("src")))
        if src.scheme != "https" or src.path.endswith("/recorder.js"):
            continue
        legacy = (
            authority == "cloud.umami.is" and src.geturl() == "https://analytics.umami.is/script.js"
        )
        if src.netloc != authority and not legacy:
            continue
        domains = script.get("data-domains")
        if domains and host not in [s.strip() for s in domains.split(",")]:
            continue
        if script.get("data-auto-track") != "false":
            return
    from .public_components import next_scripts

    if (authority, site["tracker"]) in next_scripts(tree, host, official=True):
        return
    # In this pinned Butterfly build automatic collection is disabled.
    # The loader sends the actual path once on load and after PJAX navigation.
    # This exception validates installation only. Never execute the script,
    # read a widget credential or use it as counter evidence.
    if (
        host == "www.oxue.de"
        and ref["sha256"] == "8c19f32575e1ca6ae1eac247439dad0d5bdc6f1dff163a6638b57419a010c52e"
        and authority == "anal.224322.xyz"
    ):
        expected = (
            f"btf.getScript('https://{authority}/script.js'",
            f"'data-website-id': '{site['tracker']}'",
            "'data-auto-track': 'false'",
            "}).then(() => {\n      runTrack()",
            "umami.track(props => ({ ...props, url: window.location.pathname",
            "btf.addGlobalFn('pjaxComplete', runTrack,",
            "\n  loadUmamiJS()",
        )
        if any(
            all(fragment in code for fragment in expected) for code in tree.xpath("//script/text()")
        ):
            return
    # One archived Next.js homepage serializes its Script component. Limit
    # this exception to its pinned homepage, script origin and tracker.
    if host == "2aran.com" and authority == "cloud.umami.is":
        fragment = (
            '"src":"https://cloud.umami.is/script.js","data-website-id":"' + site["tracker"] + '"'
        )
        for value in tree.xpath("//script/text()"):
            if "afterInteractive" in value and fragment in value.replace('\\"', '"'):
                return
    # An alias control uses the publisher's Vercel rewrite. This proof
    # verifies a disclosed installation only and cannot enable CLI discovery.
    if authority == "cloud.umami.is" and verify_rewrite(host, site, tree, cache):
        return
    raise ValueError("No matching analytics installation")


def verify_rewrite(host, site, tree, cache):
    proof = STUDIES / "small-alias-route.json"
    if sha256(proof.read_bytes()).hexdigest() != (
        "9d176678bf14bd7291804ce2571b8d1b3419f9fea2ce984aca736e01cc83669e"
    ):
        raise ValueError("Changed publisher rewrite evidence")
    route = load(proof)
    if host != route["host"] or route["home"] != site["source"][host][0]:
        return False
    from .public_components import _components

    mapping, component = [read_source(ref, cache) for ref in route["sources"]]
    props = [p for p in _components(tree) if "data-website-id" in p]
    return (
        json.loads(mapping)
        == {
            "rewrites": [
                {"source": "/stats/:match*", "destination": "https://analytics.umami.is/:match*"}
            ]
        }
        and b"src = '/stats/script.js'" in component
        and b"<Script async defer data-website-id={websiteId} src={src} />" in component
        and bool(
            tree.xpath('//head/link[@rel="preload" and @as="script" and @href="/stats/script.js"]')
        )
        and props
        == [
            {
                "src": "/stats/script.js",
                "async": True,
                "defer": True,
                "data-website-id": site["tracker"],
            }
        ]
        and site["share"] in tree.xpath("//a/@href")
    )


def verified(data, lock, cache=None):
    if data["collected"] != "2026-12-23" or lock["asOf"] != "2026-11-30":
        raise ValueError("Unexpected collection or reference date")
    _, old, pool = calibration()
    sites = validate(data, old, cache)
    if lock["sites"].keys() != sites.keys():
        raise ValueError("Lost or added a prediction")
    ranked = prior_signals()
    for host, site in sites.items():
        fixed = lock["sites"][host]
        ref = site["source"][host][0]
        snapshot = site.get("map")
        home = fixed["home"]
        validate_home(home, ref["sha256"], snapshot)
        if (host.removeprefix("www.") in ranked) != fixed["ranked"]:
            raise ValueError("Rank membership changed")
        if (MONTH in site["months"]) == (SUPPLEMENT.get(host) == "other-month"):
            raise ValueError("Missing or unexpected November label")
        if fixed["v34"] is not None and predict(host, home, snapshot, pool) != fixed["v34"]:
            raise ValueError("New counters changed a frozen forecast")
        if cache is not None:
            verify_script(host, site, cache)
    if cache is not None:
        public = {h: {k: v for k, v in s.items() if k != "months"} for h, s in sites.items()}
        if freeze({"sites": public}, cache) != lock:
            raise ValueError("Source replay differs from locked predictions")
    return sites


def point_metrics(rows, field):
    supported = [r for r in rows if r[field] is not None]
    if not supported:
        return dict(eligible=len(rows), count=0, hits=0, sites=0)
    errors = np.abs(np.log([r[field] / r["actual"] for r in supported]))
    return dict(
        eligible=len(rows),
        count=len(supported),
        sites=len({r["host"] for r in supported}),
        hits=sum(
            5 * max(r[field], r["actual"]) < 9 * min(r[field], r["actual"]) for r in supported
        ),
        worst=round(float(np.exp(errors.max())), 4),
        **cn_history.score(errors),
    )


def replay(sites, lock):
    rows = []
    for h, s in sites.items():
        frozen = lock["sites"][h]
        for m, record in sorted(s["months"].items()):
            v34 = frozen["v34"]
            actual = record["pageviews"]
            previous = previous_case(h, s, m)
            # Only a complete immediately preceding same-host month can be
            # used in this separate information regime. Never bridge a gap.
            lag = previous["estimate"] if previous else None
            cold = v34["estimate"] if v34 else None
            rows.append(
                dict(
                    host=h,
                    month=m,
                    actual=actual,
                    cohort=SUPPLEMENT.get(h, "primary") if m == MONTH else "earlier",
                    filing=s["filing"],
                    v33=(frozen["v33"] or {}).get("estimate"),
                    v34=cold,
                    low=v34["low"] if v34 else None,
                    high=v34["high"] if v34 else None,
                    prior=lag,
                    withPrior=lag if lag is not None else cold,
                )
            )
    primary = [r for r in rows if r["cohort"] == "primary"]
    matched = [r for r in primary if r["v33"] and r["v34"]]
    checks = {
        "v33": point_metrics(primary, "v33"),
        "v34": point_metrics(primary, "v34"),
        "paired": point_metrics(matched, "v34"),
        "filing": point_metrics([r for r in primary if r["filing"]], "v34"),
        "supplement": point_metrics(
            [r for r in rows if r["month"] == MONTH and r["cohort"] != "primary"], "v34"
        ),
        "earlier": point_metrics([r for r in rows if r["month"] < MONTH], "v34"),
        "priorOnly": point_metrics(primary, "prior"),
        "withPrior": point_metrics(primary, "withPrior"),
        "rolling": point_metrics([r for r in rows if r["prior"]], "prior"),
    }
    checks["v34"]["inInterval"] = sum(
        r["low"] <= r["actual"] <= r["high"] for r in primary if r["v34"]
    )
    return dict(lockSha256=LOCK_SHA, checks=checks, rows=rows)


def build(cache=None):
    if sha256(LOCK.read_bytes()).hexdigest() != LOCK_SHA:
        raise ValueError("Forecast lock changed")
    lock = load(LOCK)
    sites = verified(load(INPUT), lock, cache)
    rows = observations(sites)
    for r in rows:
        if SUPPLEMENT.get(r["host"]) == "english":
            r["scope"] = "英文个人站 · 境内归属未核实"
    return dict(rows=rows), replay(sites, lock)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Optional SHA-256 evidence directory")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    public, report = build(args.cache)
    for name, data in [(OUTPUT, public), (RESULTS, report)]:
        if args.check:
            if load(name) != data:
                parser.error("Outdated " + name.name)
        else:
            write_json(name, data)
    print(report["checks"])
