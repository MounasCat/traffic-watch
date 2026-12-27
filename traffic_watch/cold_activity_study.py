"""Reproduce the V40 research comparison and predictions without network access.

Historical results have informed the choice of features. The invitation lock
contains no labels, and its original estimates and abstentions stay intact.
"""

from . import cold_activity, cold_cadence, cold_home, cold_owners, cold_reference
from .signal_sources import STUDIES
from .small_site import MONTH
from .small_snapshot import load_snapshot

LOCK = STUDIES / "cold-activity-lock.json"
REPLAY = STUDIES / "cold-activity-replay.json"


def manifest(**fields):
    return dict(
        month=MONTH,
        model=cold_activity.MODEL,
        calibration=cold_reference.DIGEST,
        inputs=cold_cadence.DIGEST,
        **fields,
    )


def invitations():
    """Reuse both original cohorts. Never request or accept a PV observation."""
    owners = cold_owners.sites()
    inputs = load_snapshot(cold_owners.CONTEXT)
    first = load_snapshot(cold_owners.OUTPUT)["sites"]
    second = load_snapshot(cold_home.LOCK)["sites"]
    if (
        owners.keys() != inputs.keys()
        or first.keys() != owners.keys()
        or first.keys() & second.keys()
        or len(second) != 85
    ):
        raise ValueError("Different invitations")

    sites = {}
    for batch, rows in (("owners", first), ("homes", second)):
        for host, row in rows.items():
            if batch == "owners":
                site = owners[host]
                home, snapshot = site["home"], site["map"]
                context = inputs[host]["context"]
                if row["homeSha256"] != home["homeSha256"]:
                    raise ValueError("Homepage differs from the original invitation")
            else:
                home, snapshot = row["home"], None
                context = {**row["context"], "homeSha256": home["homeSha256"]}
            cold_cadence.check(context, home)
            point = None
            if row["primary"] is not None:
                point = cold_activity.forecast(host, home, snapshot, context)
            sites[host] = dict(
                batch=batch,
                homeSha256=home["homeSha256"],
                point=cold_owners.limits(point),
            )
    return manifest(sites=sites)


def historical():
    """Apply the same source exclusions and eligibility as the historical V37 run."""
    from . import cold_replay

    cases = {host: fields for host, *fields in cold_replay.previous_sites()}
    panels = load_snapshot(cold_replay.RESULTS)["rows"]
    contexts = cold_cadence.contexts()
    if contexts.keys() != cases.keys():
        raise ValueError("Historical contexts differ")
    results = {}
    for panel, before in panels.items():
        after = []
        for old in before:
            host = old["host"]
            source, home, snapshot, filing, actual = cases[host]
            prediction = None
            if old["estimate"] is not None:
                exclude = {
                    h for h, info in cases.items() if panel == "source" and info[0] == source
                }
                prediction = cold_activity.forecast(
                    host, home, snapshot, contexts[host], exclude=exclude
                )
            after.append(cold_replay.observation(host, filing, actual, prediction))
        results[panel] = after
    return manifest(rows=results)


def compare(rows):
    """Count each site at most once per split. Include every abstention."""
    from . import cold_pairs, cold_replay

    datasets = {
        "v37": load_snapshot(cold_replay.RESULTS)["rows"],
        "v38": load_snapshot(cold_pairs.RESULTS)["challengerRows"],
        "v40": rows,
    }
    for key in ("site", "source", "transfer"):
        groups = {}
        for name, data in datasets.items():
            part = data[key]
            if key != "transfer":
                part = part + data["transfer"]
            if len({r["host"] for r in part}) != len(part):
                raise ValueError("Repeated site in historical comparison")
            groups[name] = part
        v38 = cold_pairs.compare(groups["v37"], groups["v38"])
        v40 = cold_pairs.compare(groups["v37"], groups["v40"])
        yield key, v38["primary"], v38["challenger"], v40["challenger"]


if __name__ == "__main__":
    result = historical()
    if result != load_snapshot(REPLAY) or invitations() != load_snapshot(LOCK):
        raise SystemExit("V40 predictions do not match the archive")
    for panel, *summaries in compare(result["rows"]):
        print(panel, "V37 / V38 / V40")
        for summary in summaries:
            print(summary["all"], "at least 5x", summary["largeErrors"])
