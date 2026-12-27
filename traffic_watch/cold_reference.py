"""Small, reproducible training table for the counter-free estimator.

Build once from the frozen studies. The CLI needs only this compact table.
Each row starts with its exclusion domain so a related target can be skipped
before parsing any of that peer's features or outcomes.
"""

import argparse
import json
from hashlib import sha256
from importlib.resources import files
from zipimport import zipimporter

from .io import json_bytes, staged_file
from .signal_sources import STUDIES
from .sitemap_month import homepage
from .small_site import Peer


def model_file(name):
    """A standalone zip application has no physical studies directory."""
    if isinstance(__loader__, zipimporter):
        return files("traffic_watch") / "model" / name
    return STUDIES / name


TABLE = model_file("cold-reference.tsv")
DIGEST = "beb79d86e5b9f4e717c94a1058aceec45dbc1bd19731daf84d0da251030aa27f"

# These are exclusion boundaries for the fixed panel, not a general-purpose
# public suffix list. Different users of a shared publishing service are peers.
_SHARED = ("github.io", "js.cool", "dpdns.org", "qzz.io", "us.kg", "edu.cn")


def boundary(name: str) -> str:
    labels = name.split(".")
    parts = 3 if ".".join(labels[-2:]) in _SHARED else 2
    return ".".join(labels[-parts:])


def build() -> bytes:
    from .small_capacity import panel

    _, sites, peers = panel()
    rows = []
    for name, peer in sorted(peers.items()):
        if set(sites[name]["source"]) != {name}:
            continue
        # A few BLAS / libm combinations differ below the 13th significant
        # digit. Canonicalize the inputs, never the integer PV score.
        fields = [None if x is None else float(f"{x:.13g}") for x in peer.features]
        data = dict(
            landing=peer.landing,
            features=fields,
            response=float(f"{peer.response:.13g}"),
            actual=peer.actual,
        )
        rows.append(f"{boundary(name)}\t{name}\t".encode() + json_bytes(data))
    if len(rows) != 36 or len({line.split(b"\t")[0] for line in rows}) != len(rows):
        raise ValueError("Unexpected number of independent training sites")
    return b"".join(rows)


def peers(target: str, *, exclude=()) -> dict[str, Peer]:
    """Withhold the target including www, subdomains and explicit related cases."""
    target = homepage(target)
    raw = TABLE.read_bytes()
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unexpected calibration table")
    omitted = {boundary(homepage(name)) for name in exclude}
    pool = {}
    for line in raw.splitlines():
        group, name, data = line.decode().split("\t")
        if group in omitted or target == group or target.endswith("." + group):
            continue
        pool[name] = Peer(**json.loads(data))
    return pool


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Rebuild the published training table")
    args = parser.parse_args()
    table = build()
    if args.write:
        with staged_file(TABLE) as tmp:
            tmp.write_bytes(table)
    elif table != TABLE.read_bytes() or sha256(table).hexdigest() != DIGEST:
        parser.error("Reference differs from the original panel")
    print(sha256(table).hexdigest(), TABLE.name)
