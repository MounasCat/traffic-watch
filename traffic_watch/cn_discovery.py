"""Can the URL-only client find the public counter that supplied a prior month?

This is a retrospective *discovery* replay. It never contacts a site or copies a
session token. It tests link discovery against the archived pages and tracker
bindings. It does not imply that a dashboard still responds today.
"""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

from .cn_external import read_source
from .cn_verified import point_metrics
from .io import write_json
from .previous_month import BEFORE, CURRENT, project
from .public_month import discover
from .signal_sources import STUDIES, load

RESULTS = STUDIES / "small-discovery.json"
WIDGETS = STUDIES / "small-widget.json"
GROUPS = ("cn-verified", "cn-followup", "cn-transfer")


def route(host, site, cache, *, components=False, hosted=False):
    """Replay the CLI against archived responses, selected by requested URL."""
    refs = site["source"][host]
    home = read_source(refs[0], cache)
    served = []
    widget = load(WIDGETS).get(host, [])

    def linked(url):
        if len(served) < len(widget) and widget[len(served)]["url"] == url:
            item = widget[len(served)]
            served.append(item["sha256"])
            return read_source(item, cache)
        if len(refs) != 2 or refs[1]["url"] != url or not url.startswith(f"https://{host}/"):
            raise FileNotFoundError("Requested public page was not archived")
        served.append(refs[1]["sha256"])
        return read_source(refs[1], cache)

    try:
        found = discover(host, home, linked, components=components)
    except FileNotFoundError:
        return "unarchived"
    if not found and hosted:
        from .public_month import hosted_dashboard

        found = hosted_dashboard(host, home)
    if not found:
        return "absent"
    origin, key, tracker, ref = found
    # A slug or display theme can differ, but never the share, tracker,
    # dashboard origin or explicit analytics region.
    path = urlsplit(ref).path
    expected = urlsplit(site["share"])
    prefix, _, suffix = expected.path.partition("/share/")
    if (
        origin != expected.netloc
        or key != suffix.split("/")[0]
        or tracker != site["tracker"]
        or (path.startswith("/analytics/") and path.split("/share/")[0] != prefix)
    ):
        return "unmatched"
    if widget and served == [item["sha256"] for item in widget]:
        return "repository"
    return "linked" if served else "home"


def replay(*, cache=None, routes=None):
    """The mode without originals reuses a published discovery decision for each host."""
    if (cache is None) == (routes is None):
        raise ValueError("Supply either original documents or frozen route metadata")
    records = []
    widgets = load(WIDGETS)
    for name in GROUPS:
        sites = load(STUDIES / (name + ".json"))["sites"]
        rows = load(STUDIES / (name + "-results.json"))["rows"]
        for row in rows:
            if row["month"] != CURRENT or row["cohort"] != "primary":
                continue
            host = row["host"]
            if "automatic" in row:
                # Later URL forecasts have their own precommitted evaluation.
                continue
            site = sites[host]
            binding = site["source"][host]
            if set(site["source"]) != {host}:
                raise ValueError("A merged host cannot supply a primary forecast")
            source = routes.get(host) if routes is not None else route(host, site, cache)
            if source not in ("home", "linked", "repository", "unarchived", "unmatched", "absent"):
                raise ValueError("Unknown discovery result")
            if source == "linked" and (
                len(binding) != 2 or not binding[1]["url"].startswith(f"https://{host}/")
            ):
                raise ValueError("A pinned repository is not a homepage link")
            if source == "repository" and (
                len(binding) != 2
                or host not in widgets
                or len(widgets[host]) != 2
                or widgets[host][1]["sha256"] != binding[1]["sha256"]
                or not binding[1]["url"].startswith("https://raw.githubusercontent.com/")
            ):
                raise ValueError("Widget does not match the pinned public source")
            # Mask the target counter. Only October can supply a prior forecast.
            earlier = site["months"].get(BEFORE)
            prior = project(earlier["hosts"][host]["days"]) if earlier else None
            if prior != row["prior"]:
                raise ValueError("Prior-month replay mismatch")
            version = "v34" if name == "cn-verified" else "v36"
            estimator = row[version]
            direct = source in ("home", "linked")
            detected = direct or source == "repository"
            records.append(
                {
                    "host": host,
                    "model": version,
                    "homeSha256": binding[0]["sha256"],
                    "route": source,
                    "linkedSha256": binding[1]["sha256"]
                    if source in ("linked", "repository")
                    else None,
                    "filing": row["filing"],
                    "cold": estimator,
                    "prior": prior,
                    "discoverable": prior if detected else None,
                    "noRepository": prior if direct and prior else estimator,
                    "automatic": prior if detected and prior else estimator,
                    "allPrior": prior or estimator,
                    "actual": row["actual"],
                }
            )
    hosts = {r["host"] for r in records}
    if len(hosts) != len(records) or (routes is not None and set(routes) != hosts):
        raise ValueError("Repeated or missing hosts in discovery replay")

    def counts(group):
        return {
            key: point_metrics(group, key)
            for key in ("cold", "prior", "discoverable", "noRepository", "automatic", "allPrior")
        }

    checks = {
        "v34": counts([r for r in records if r["model"] == "v34"]),
        "v36": counts([r for r in records if r["model"] == "v36"]),
        "v36Filing": counts([r for r in records if r["model"] == "v36" and r["filing"]]),
        "filing": counts([r for r in records if r["filing"]]),
    }
    return dict(month=CURRENT, preceding=BEFORE, rows=records, checks=checks)


def verify():
    published = load(RESULTS)
    routes = {r["host"]: r["route"] for r in published["rows"]}
    if replay(routes=routes) != published:
        raise ValueError("Changed discovery evidence or scores")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Original SHA-256 files for both rounds")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.cache:
        report = replay(cache=args.cache)
        if args.check:
            if report != load(RESULTS):
                parser.error("Archived pages no longer reproduce the published routes")
        else:
            write_json(RESULTS, report)
    elif not args.check:
        parser.error("Rebuilding requires original documents")
    verify()
    print(load(RESULTS)["checks"])
