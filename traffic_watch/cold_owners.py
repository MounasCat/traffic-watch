"""Freeze URL-only estimates for every visible filing in the reviewed V36 snapshot.

This is a prospective invitation to site owners. It has no observed labels.
A homepage can indicate statistics links but cannot prove a report is private.
"""

import argparse
import re
from hashlib import sha256
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from lxml import html

from . import cold_cadence, cold_reference, cold_start
from .io import write_json
from .signal_sources import STUDIES
from .small_site import MONTH
from .small_snapshot import load_snapshot, validate_site

INPUT = STUDIES / "small-snapshot.json"
CONTEXT = STUDIES / "cold-owner-inputs.json"
OUTPUT = STUDIES / "cold-owner-lock.json"

# A link is enough to request review, never to infer a valid traffic report.
# Avoid copying statistics, identifiers, text or dashboard URLs into the lock.
_LINK = re.compile(
    r"(?:访问|访客|网站|流量|浏览量|全站|站点|数据)统计|站点数据|访问量|流量报告|"
    r"(?<![a-z])(?:webstats?|statistics|analytics|visitors?|stats|traffic|"
    r"plausible|matomo|umami|goatcounter|statcounter|51\.la|cnzz|tongji)(?![a-z])",
    re.I,
)


def has_link(host, raw, *, include_icons=False):
    tree = html.document_fromstring(raw, parser=html.HTMLParser(encoding="utf-8", no_network=True))
    for anchor in tree.xpath("//a[@href and not(ancestor::template or ancestor::script)]"):
        try:
            link = urlsplit(urljoin(f"https://{host}/", anchor.get("href", "").strip()))
        except ValueError:
            continue
        if link.scheme not in ("http", "https") or not link.hostname:
            continue
        label = " ".join(anchor.xpath(".//text()|@title|@aria-label|.//img/@alt"))
        # Keep the first scan reproducible. A later review can also inspect
        # accessibility labels inside icon-only links and public report paths.
        if include_icons:
            label += " " + " ".join(anchor.xpath(".//@title|.//@aria-label"))
            if link.path.startswith("/public-dashboards/"):
                return True
        if _LINK.search(" ".join((link.hostname, link.path, label))):
            return True
    return False


def sites():
    snapshot = load_snapshot(INPUT)
    rows = {k: s for k, s in snapshot["sites"].items() if s["icp"]}
    groups = {cold_reference.boundary(name) for name in rows}
    if len(snapshot["sites"]) != 470 or len(rows) != 92 or len(groups) != len(rows):
        raise ValueError("The owner cohort has changed")
    for host, row in rows.items():
        validate_site(host, row)
        if len(cold_reference.peers(host)) != 36:
            raise ValueError("A historical reference overlaps the invitation")
    return dict(sorted(rows.items()))


def extract(folders, *, include_icons=False):
    data = {}
    for host, row in sites().items():
        digest = row["home"]["homeSha256"]
        path = next((p / digest for p in folders if (p / digest).is_file()), None)
        if not path or path.is_symlink() or path.stat().st_size > 4_000_000:
            raise ValueError(f"Missing or unusable original for {host}")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError("Original homepage differs")
        data[host] = dict(
            linkHint=has_link(host, raw, include_icons=include_icons),
            context=cold_cadence.evidence(raw, host),
        )
    return data


def limits(report):
    if not report:
        return None
    return {k: report[k] for k in ("estimate", "low", "high", "caution")}


def freeze(records):
    cohort = sites()
    if cohort.keys() != records.keys():
        raise ValueError("All filing candidates must be included")
    output = {}
    for host, site in cohort.items():
        info = records[host]
        if set(info) != {"linkHint", "context"} or type(info["linkHint"]) is not bool:
            raise ValueError("Unexpected owner input")
        primary = cold_start.forecast(host, site)
        context = info["context"]
        cold_cadence.check(context, site["home"])
        candidate = (
            cold_cadence.forecast(host, site["home"], site["map"], context) if primary else None
        )
        output[host] = dict(
            capturedAt=site["capturedAt"],
            homeSha256=context["homeSha256"],
            linkHint=info["linkHint"],
            primary=limits(primary),
            challenger=limits(candidate),
        )
    return dict(
        month=MONTH,
        primary="v37-structure",
        challenger="v38-cadence",
        sourceSha256=sha256(INPUT.read_bytes()).hexdigest(),
        sites=output,
    )


def controls():
    """Recheck the three plugin controls without adding them to the ICP set."""
    path = STUDIES / "cold-owner-controls.json"
    if sha256(path.read_bytes()).hexdigest() != (
        "095b41c389dae24aacfe83f7562bfeebf49f39919a60fb6be29c5c6409be44e4"
    ):
        raise ValueError("Unexpected controls")
    original = load_snapshot(INPUT)["sites"]
    records = load_snapshot(path)
    for host, locked in records.items():
        site = original[host]
        primary = cold_start.forecast(host, site)
        alternate = cold_cadence.forecast(host, site["home"], site["map"], locked["context"])
        if (
            site["icp"]
            or limits(primary) != locked["primary"]
            or limits(alternate) != locked["challenger"]
        ):
            raise ValueError("Control prediction mismatch")
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache", nargs="+", type=Path, help="Optional directories of the original homepages"
    )
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.write and not args.cache:
        parser.error("Writing requires original homepage captures")
    inputs = extract(args.cache) if args.cache else load_snapshot(CONTEXT)
    lock = freeze(inputs)
    controls()
    if args.cache:
        review = extract(args.cache, include_icons=True)
        print(
            "Additional link hints:",
            [k for k, v in review.items() if v["linkHint"] and not inputs[k]["linkHint"]],
        )
    if args.write:
        write_json(CONTEXT, inputs)
        write_json(OUTPUT, lock)
    elif inputs != load_snapshot(CONTEXT) or lock != load_snapshot(OUTPUT):
        parser.error("Archived inputs or forecasts differ")
    print(
        len(inputs),
        "owner invitations,",
        sum(s["linkHint"] for s in inputs.values()),
        "link hints, no PV labels",
    )
