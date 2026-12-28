"""Replay nine known auxiliary sites without changing the 45-site benchmark.

The historical files recorded separate homepage and sitemap hashes. We retain
only structure derived from the matching homepage. These are post-hoc controls.
"""

from . import (
    cold_activity,
    cold_cadence,
    cold_calendar,
    cold_reference,
    small_public,
    small_snapshot,
    week_replay,
)
from .cn_months import verify_part
from .cold_followup import pinned
from .signal_sources import STUDIES

DIGEST = "d755e3a2cd0f5997c06ef0c08984453cd291723f552c855d27ace8abcaf57a52"


def estimates(host, item, source):
    """Recreate the V37 and V40 points, using no traffic from this host."""
    home = item["home"]
    snapshot = source["map"]
    if list(source["source"]) != [host]:
        raise ValueError("Shared host or changed publisher")
    ref = source["source"][host][0]
    if ref != {"url": f"https://{host}/", "sha256": home["homeSha256"]}:
        raise ValueError("Different homepage")
    # One high-volume control has a map tied to a different page capture.
    # Use only its recorded homepage. No synthetic timestamp or map retry.
    same = snapshot["homeSha256"] == home["homeSha256"]
    if item["map"] is not same or same != (item["group"] != "ranked-home-only"):
        raise ValueError("Mismatched homepage and sitemap")
    if not same:
        snapshot = None
    small_snapshot.validate_home(home, home["homeSha256"], snapshot)
    cold_cadence.check(item["context"], home)
    if not snapshot and not (home["links"] and (home["datedDays"] or home["archive"])):
        raise ValueError("Insufficient archived page structure")
    pool = cold_reference.peers(host)
    domain = cold_reference.boundary(host)
    if len(pool) != item["peers"] or any(cold_reference.boundary(h) == domain for h in pool):
        raise ValueError("Unexpected training domain")
    main = small_public.display(host, home, snapshot, pool)
    activity = cold_activity.forecast(host, home, snapshot, item["context"])
    return {"V37": main["estimate"], "V40": activity["estimate"]}


def observations():
    """Verify exact-host series, including historical backfill on the same tracker."""
    # Authenticate all eight existing input files before reading the additional
    # controls. The earlier verifier intentionally omits several of these sites.
    week_replay.published()
    files = (*week_replay.PANELS, *week_replay.EARLIER)
    data = {name: small_snapshot.load_snapshot(STUDIES / f"{name}.json") for name in files}
    entries = pinned("controls", DIGEST)
    if len(entries) != 9 or entries.keys() & cold_calendar.frozen().keys():
        raise ValueError("Unexpected control sample")
    trackers = set()
    rows = []
    for host, item in entries.items():
        source = data[item["panel"]]["sites"][host]
        if source["tracker"] in trackers:
            raise ValueError("Repeated control tracker")
        trackers.add(source["tracker"])
        points = estimates(host, item, source)
        reports = {}
        for month, report in source["months"].items():
            if (
                list(report["hosts"]) != [host]
                or report["pageviews"] != report["hosts"][host]["pageviews"]
            ):
                raise ValueError("Control is not a single host")
            reports[month] = report["hosts"][host]
        for name in week_replay.EARLIER:
            for past in data[name]["observations"]:
                if past["host"] == host:
                    if past["month"] in reports:
                        raise ValueError("Repeated calendar in backfill")
                    reports[past["month"]] = past

        for month, part in sorted(reports.items()):
            verify_part(source, host, month, part)
            rows.append(
                dict(
                    host=host,
                    month=month,
                    group=item["group"],
                    filing=bool(source.get("filing")),
                    actual=part["pageviews"],
                    **{
                        k: cold_calendar.scale(p, cold_calendar.DAYS[month])
                        for k, p in points.items()
                    },
                )
            )
    return rows
