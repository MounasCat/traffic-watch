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


def freeze(inputs, cache):
    """Run exactly the same public feature capture through the three URL models."""
    sites = inputs["sites"]
    if not sites or set(inputs) - {"sites", "asOf", "timezone", "collected"}:
        raise ValueError("Expected a nonempty label-free collection")
    previous = registry() | load(INPUT)["sites"]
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
        # Preserve public map aggregates and digests for subsequent offline scoring.
        result["map"] = snapshot
    return locked


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    predictions = freeze(load(args.manifest), args.cache)
    with args.output.open("xb") as output:
        output.write(json_bytes(predictions))
