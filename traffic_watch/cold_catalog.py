"""Build the public archive and embed it in the standalone HTML checker.

The checker only needs estimates and provenance. Publisher reports and
visitor data do not belong in this table. Replays from the earlier snapshot
are always identified separately from pre-recorded predictions.
"""

import argparse
from base64 import b64encode
from collections import Counter
from hashlib import sha256
from pathlib import Path

from . import (
    cold_home,
    cold_homepage_study,
    cold_inventory_study,
    cold_owners,
    cold_pairs,
    cold_reference,
    cold_start,
    small_capacity,
)
from .io import json_bytes, staged_file, write_json
from .signal_sources import PUBLIC, STUDIES
from .small_public import display
from .small_site import MONTH
from .small_snapshot import load_snapshot, validate_snapshot

OUTPUT = PUBLIC / "cold-catalog.json"
PORTABLE = Path(__file__).resolve().parents[1] / "docs/traffic-watch-check-url.html"
TEMPLATE = PUBLIC.parent / "blind" / "portable.html"
OWNER_COMMIT = "468c099d496398b0eec316bca0b6298ad2f5143c"
SOURCES = {
    # A replay points to its captured inputs. Its prediction was computed later.
    "replay": ["e21777feee0251675aa4558ba8a826e09b020e98", "small-snapshot.json"],
    "activity": ["3e7b01978bb75d3fd6d11afafcb4a97a7fa1d9b4", "cold-activity-lock.json"],
    "homeLinks": ["9b0d8ba0742702d8c7692bf88445afdff373ffe2", "cold-link-lock.json"],
    "inventory": ["22e28e595d21c42a12b49fca02dcfa72b78abf68", "cold-inventory-owners.json"],
    "owners": [OWNER_COMMIT, "cold-owner-lock.json"],
    "homes": ["4119240dbc0abb0d15d8c4b430e9c51c0b53b167", "cold-cn-home-01.json"],
    "control": [OWNER_COMMIT, "cold-owner-controls.json"],
    "01": ["f37fd619987d847744d688c20d984cd859bff44b", "cold-lock-01.json"],
    "02": ["745621c0dc8e0edeb3448f3e7ecd2e33cae91647", "cold-lock-02.json"],
    "03": ["f13c0046982040e300d43e7443abfd4fdfe2329e", "cold-lock-03.json"],
    "04": ["606d15ef0b938c78a2557062833686fc60c4e49f", "cold-lock-04.json"],
}


def item(batch, captured, primary, challenger=None):
    """Export a small whitelist so the public page cannot display raw inputs."""
    record = dict(batch=batch, day=captured[:10], basis=cold_start.basis(primary))
    if primary:
        record.update(
            estimate=primary["estimate"],
            low=primary["low"],
            high=primary["high"],
            peers=primary["sites"],
        )
        if primary["group"] == "thin":
            record["thin"] = True
        if challenger:
            record["experimental"] = challenger["estimate"]
    return record


def review():
    """After network recovery, one more public share disallowed access."""
    first = STUDIES / "cold-cn-review-01.json"
    later = STUDIES / "cold-cn-review-02.json"
    one, two = load_snapshot(first), load_snapshot(later)
    if (
        sha256(later.read_bytes()).hexdigest()
        != "7334dd34af49713e5155e86bb4b3e182c39399c7696046c0e89788df31ff01d6"
        or two["firstPassSha256"] != sha256(first.read_bytes()).hexdigest()
        or two["lastReviewUTC"] <= one["lastReviewUTC"]
        or two["verifiedReports"] != 0
        or sum(two["counts"].values()) != 85
        or any(
            one[k] != two[k]
            for k in ("predictionCommit", "lockSha256", "hosts", "month", "homepageHints")
        )
    ):
        raise ValueError("Changed follow-up population")
    return two


def error_band(p, a):
    """An integer floor preserves strict membership at every hundredth."""
    return -1 if p is None else 100 * max(p, a) // min(p, a)


def comparison_bands():
    """Return historical threshold bins, without names or pageview totals.

    Columns are a group mask, three host-held-out models, three source-held-out
    models, and the source-held-out test that selects its rule inside each fold.
    """
    from . import cold_activity_study, cold_replay, cold_selection

    baseline = load_snapshot(cold_replay.RESULTS)["rows"]
    compare = load_snapshot(cold_pairs.RESULTS)["challengerRows"]
    activity = load_snapshot(cold_activity_study.REPLAY)["rows"]
    _, nested = cold_selection.replay()
    columns = [
        model[split] + model["transfer"]
        for split in ("site", "source")
        for model in (baseline, compare, activity)
    ]

    def band(item):
        return error_band(item["estimate"], item["actual"])

    rows = []
    for first, *rest in zip(*columns, nested, strict=True):
        if any(r["host"] != first["host"] or r["actual"] != first["actual"] for r in rest):
            raise ValueError("Historical comparison order or outcomes differ")
        flags = int(bool(first["filing"]))
        if first["actual"] < 1000:
            flags |= 2
        if first["source"] == "transfer":
            flags |= 4
        rows.append([flags, band(first), *map(band, rest)])
    return sorted(rows)


def homepage_bands():
    """Anonymous V42 replay. Fields after the flags are two four-model folds."""
    from .cold_combined_study import replay

    rows = replay()
    source = {r["host"]: r for r in rows["source"]}
    models = ("homepage", "posts", "citations", "combined")
    groups = []
    for item in rows["site"]:
        held = source[item["host"]]
        if any(item[k] != held[k] for k in ("filing", "mapped", "source", "actual")):
            raise ValueError("Mismatched homepage checks")
        flags = int(item["filing"]) | (2 if item["actual"] < 1000 else 0)
        flags |= 4 if item["source"] == "transfer" else 0
        flags |= 8 if not item["mapped"] else 0
        group = [flags]
        for row in (item, held):
            if any((row[k] is None) != (row["homepage"] is None) for k in models):
                raise ValueError("A comparison changed coverage")
            for k in models:
                group.append(error_band(row[k], item["actual"]))
        groups.append(group)
    return sorted(groups)


def build():
    cold_home.verify()
    review()
    homes = load_snapshot(cold_home.LOCK)["sites"]
    snapshot = load_snapshot(cold_owners.INPUT)
    validate_snapshot(snapshot)
    archived = snapshot["sites"]
    invitations = cold_owners.freeze(load_snapshot(cold_owners.CONTEXT))
    if invitations != load_snapshot(cold_owners.OUTPUT):
        raise ValueError("Changed owner estimates")
    controls = cold_owners.controls()
    sites = {}

    # Reuse one fit only after proving that every archived feed has support
    # and none shares a calibration boundary with an excluded target.
    peers = cold_reference.peers("unseen.example")
    models = {False: small_capacity.estimator(peers, False)}
    for host, site in archived.items():
        if cold_reference.peers(host).keys() != peers.keys():
            raise ValueError("Related site in the public snapshot")
        if not site["map"] and not site["home"]["links"]:
            raise ValueError("Insufficient structural input")
        primary = display(host, site["home"], site["map"], peers, models=models)
        if host in invitations["sites"]:
            batch, lock = "owners", invitations["sites"][host]
        elif host in controls:
            batch, lock = "control", controls[host]
        else:
            batch, lock = "replay", {}
        if lock and cold_owners.limits(primary) != lock["primary"]:
            raise ValueError("Catalog differs from a pre-registered point")
        sites[host] = item(batch, site["capturedAt"], primary, lock.get("challenger"))

    if sites.keys() & homes.keys():
        raise ValueError("The new invitations must be disjoint")
    for host, row in homes.items():
        site = dict(
            home=row["home"],
            map=None,
            icp=False,
            url=f"https://{host}/",
            capturedAt=row["capturedAt"],
        )
        primary = cold_start.forecast(host, site)
        sites[host] = item("homes", row["capturedAt"], primary, row["challenger"])

    locked = cold_pairs.locks()
    if sites.keys() & locked.keys():
        raise ValueError("A public report cannot overwrite an owner invitation")
    for batch in cold_pairs.BATCHES:
        for host in load_snapshot(STUDIES / SOURCES[batch][1])["sites"]:
            capture = locked[host]
            day = capture["history"][-1]["at"]
            sites[host] = item(batch, day, capture["primary"], capture["challenger"])

    # The later experiment has separate provenance. Do not silently replace
    # either comparison in an old lock or publish it on the public controls.
    activity = load_snapshot(STUDIES / SOURCES["activity"][1])
    selected = {h: r for h, r in sites.items() if r["batch"] in ("homes", "owners")}
    if (
        activity["month"] != MONTH
        or activity["model"] != "v40-activity"
        or activity["sites"].keys() != selected.keys()
    ):
        raise ValueError("Unexpected V40 invitation panel")
    for host, record in selected.items():
        entry = activity["sites"][host]
        point = entry["point"]
        if entry["batch"] != record["batch"] or bool(point) != ("estimate" in record):
            raise ValueError("Changed availability or cohort")
        if point:
            record["activity"] = point["estimate"]
    linked = cold_homepage_study.linked_estimates()
    if linked.keys() != {h for h, r in selected.items() if r["basis"] == "homepage"}:
        raise ValueError("Link study must cover the original homepage group only")
    for host, value in linked.items():
        selected[host]["homeLinks"] = value
    sizes = cold_inventory_study.invitation_points()
    if sizes.keys() != linked.keys():
        raise ValueError("Changed homepage comparison group")
    for host, check in sizes.items():
        if check is not None:
            selected[host]["inventory"] = {k: check[k] for k in ("method", "articles", "estimate")}
    return dict(
        month=MONTH,
        sources=SOURCES,
        invitations=len(selected),
        invitationPoints=sum("estimate" in r for r in selected.values()),
        sites=dict(sorted(sites.items())),
        comparison=comparison_bands(),
        homepageComparison=homepage_bands(),
    )


def embed(page, data):
    """Refresh the JSON data island without duplicating HTML, CSS or scripts."""
    marker = '<script id="archive" type="application/json">'
    if page.count(marker) != 1:
        raise ValueError("Missing or ambiguous archive placeholder")
    before, rest = page.split(marker)
    _, end, after = rest.partition("</script>")
    if not end:
        raise ValueError("Unterminated archive")
    payload = json_bytes(data).decode().rstrip().replace("<", "\\u003c")
    return before + marker + payload + end + after


def portable(page, data):
    """Authorize only the two literal blocks in the offline file.

    Browser HTML parsing normalizes line endings before checking CSP hashes.
    The JSON island is inert and independent of the executable script.
    """
    page = page.replace("\r\n", "\n").replace("\r", "\n")
    for tag in ("style", "script"):
        token = "{{" + tag + "Hash}}"
        start = f"<{tag}>"
        if page.count(token) != 1 or page.count(start) != 1:
            raise ValueError("Missing or ambiguous offline block")
        body, end, _ = page.split(start)[1].partition(f"</{tag}>")
        if not end:
            raise ValueError("Unterminated inline block")
        digest = b64encode(sha256(body.encode()).digest()).decode("ascii")
        page = page.replace(token, digest)
    return embed(page, data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = build()
    original = PORTABLE.read_text(encoding="utf-8")
    updated = portable(TEMPLATE.read_text(encoding="utf-8"), result)
    if args.write:
        write_json(OUTPUT, result)
        with staged_file(PORTABLE) as target:
            target.write_text(updated, encoding="utf-8")
    elif load_snapshot(OUTPUT) != result or updated != original:
        raise SystemExit("Refresh the browser catalog")
    print(result["invitations"], "invitations", result["invitationPoints"], "returned points")
    for group in ("batch", "basis"):
        print(group, Counter(r[group] for r in result["sites"].values()))
