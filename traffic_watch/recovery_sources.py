"""Retain the most recent matched CrUX origin for domains absent in November."""

import argparse
import gzip
from pathlib import Path

from .io import write_json
from .reach_sources import CHROME, DIGESTS, INDEX, verified
from .signal_sources import PUBLIC, load

HISTORY = PUBLIC / "reach-history.json"


def latest_origins(lines, targets):
    # A deterministic tie-break makes the example independent of CSV order.
    matches = {}
    for line in lines:
        origin, rank = line.rstrip().split(",")
        host = origin.partition("://")[2].partition(":")[0]
        name = host
        while "." in name:
            if name in targets:
                tier = int(rank)
                count, weight, best = matches.get(name, (0, 0, (tier, host)))
                matches[name] = count + 1, weight + 1000000 // tier, min(best, (tier, host))
            name = name.partition(".")[2]
    return matches


def collect(folder, index):
    history = {}
    for i, (month, digest) in enumerate(list(DIGESTS.items())[:-1]):
        targets = {h for h, v in index.items() if v[4 + i] and not any(v[5 + i : 10])}
        path = verified(folder / (month + ".gz"), CHROME.format(month), digest)
        with gzip.open(path, "rt") as f:
            if next(f).strip() != "origin,rank":
                raise ValueError("Invalid CrUX archive")
            matches = latest_origins(f, targets)
        for name in sorted(targets):
            n, weight, (tier, host) = matches[name]
            if weight != index[name][4 + i]:
                raise ValueError("Inconsistent Chrome weight")
            history[name] = [i + 6, n, tier, host]
    return history


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Directory for the pinned CrUX archives")
    write_json(HISTORY, collect(parser.parse_args().folder, load(INDEX)["rows"]))
