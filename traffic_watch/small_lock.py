"""Freeze new URL-only predictions, with no input fields for observed PV."""

import argparse
import re
from pathlib import Path

from .cn_history import registry
from .cn_verified import INPUT
from .io import json_bytes
from .signal_sources import load
from .small_blind import freeze as freeze_v34
from .small_v36 import panel, predict


def freeze(inputs, cache, *, revised=False, links=False):
    """Run every requested URL model on the same captured public inputs."""
    sites = inputs["sites"]
    if not sites or set(inputs) - {"sites", "asOf", "timezone", "collected"}:
        raise ValueError("Expected a nonempty label-free collection")
    previous = registry() | load(INPUT)["sites"]
    if links:
        from . import small_links

        if not revised:
            raise ValueError("The link experiment must include both prior V36 models")
        _, _, link_pool = small_links.panel()
    if revised:
        from . import small_capacity
        from .cn_followup import INPUT as SEEN

        previous.update(load(SEEN)["sites"])
        _, _, revised_pool = small_capacity.panel()
    known = {h.removeprefix("www.") for row in previous.values() for h in row["source"]}
    trackers = {r["tracker"] for r in previous.values()}
    inputs_v34 = {}
    templates = {}
    for host, site in sites.items():
        base = host.removeprefix("www.")
        if base in known or site.get("tracker") in trackers:
            raise ValueError("Known domain or tracker")
        known.add(base)
        if "tracker" in site:
            trackers.add(site["tracker"])
        clean = site.copy()
        if "sourceKind" in clean:
            if clean.pop("sourceKind") != "github-pages-source-template":
                raise ValueError("Unexpected source material")
            ref = clean.pop("commit")
            if not re.fullmatch("[0-9a-f]{40}", ref):
                raise ValueError("Expected the source commit used for the build")
            templates[host] = ref
        inputs_v34[host] = clean
    # This also verifies the homepage hash, optional map and old V33 baseline.
    locked = freeze_v34({"sites": inputs_v34}, cache)
    if inputs.get("asOf", locked["asOf"]) != locked["asOf"]:
        raise ValueError("Unexpected feature cutoff")
    _, _, pool = panel()
    for host, result in locked["sites"].items():
        if host in templates:
            result.update(sourceKind="github-pages-source-template", commit=templates[host])
        snapshot = sites[host].get("map")
        result["v36"] = None
        if result["v34"] is not None:
            result["v36"] = predict(host, result["home"], snapshot, pool)
        if revised:
            result["capacity"] = (
                small_capacity.predict(host, result["home"], snapshot, revised_pool)
                if result["v34"] is not None
                else None
            )
        if links:
            home = result["home"]
            raw = (cache / home["homeSha256"]).read_bytes()
            result["mix"] = small_links.link_mix(raw, host)
            result["links"] = (
                small_links.predict(host, home, snapshot, raw, link_pool)
                if result["v34"] is not None
                else None
            )
        # Preserve public map aggregates and digests for subsequent offline scoring.
        result["map"] = snapshot
    return locked


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--revised", action="store_true", help="Include the revised 38-site model")
    parser.add_argument("--links", action="store_true", help="Include experimental link weights")
    args = parser.parse_args()
    predictions = freeze(load(args.manifest), args.cache, revised=args.revised, links=args.links)
    with args.output.open("xb") as output:
        output.write(json_bytes(predictions))
