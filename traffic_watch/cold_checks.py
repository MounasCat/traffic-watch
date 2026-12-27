"""Reconcile new public reports without changing the locked trial population.

The two counters do not establish a common time zone or the same coverage.
Preserve them as separate case studies. Do not turn a missing report into
zero, a second project domain into a host count, or a replay into a trial.
"""

from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from . import cold_catalog, cold_pairs, cold_product, cold_reference, cold_replay
from .counter_51 import month_dates
from .signal_sources import STUDIES
from .small_public import display
from .small_site import MONTH
from .small_snapshot import load_snapshot

PUBLIC = STUDIES / "cold-check-public.json"
PURPOSE = STUDIES / "cold-check-purpose.json"
PRODUCT_LOCK = STUDIES / "cold-product-04.json"
COMMITTED = {
    "01": "2026-12-27T18:01:31Z",
    "02": "2026-12-27T18:36:48Z",
    "03": "2026-12-27T18:44:43Z",
    "04": "2026-12-27T18:55:37Z",
}


def _pinned(path: Path, digest: str):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Changed evidence file {path.name}")
    return load_snapshot(path)


def _after_lock(batch, timestamp):
    when = datetime.fromisoformat(timestamp)
    if not when.tzinfo or when.astimezone(UTC) <= datetime.fromisoformat(COMMITTED[batch]):
        raise ValueError("Report must follow the prediction")


def portal(report, locked):
    """The two independent host tables and the 30 daily rows must agree."""
    host = report["host"]
    dates = month_dates(MONTH)
    pv = report["domainPv"]
    if (
        host != "foldcraftlauncher.cn"
        or report["lock"] != cold_catalog.SOURCES["02"][0]
        or report["archivedHomeSHA256"] != locked[host]["site"]["home"]["homeSha256"]
        or report["scope"] != "exact-host"
        or report["timeZone"] is not None
        or (report["startDate"], report["endDate"]) != (dates[0], dates[-1])
        or sorted(report["daily"]) != dates
        or any(type(v) is not int or v <= 0 for v in report["daily"].values())
        or type(pv) is not int
        or sum(report["daily"].values()) != pv
    ):
        raise ValueError("Unreconciled domain calendar")
    repeats = report["observations"]
    if (
        len(repeats) != 2
        or repeats[0]["sha256"] != repeats[1]["sha256"]
        or repeats[0]["receivedAt"] >= repeats[1]["receivedAt"]
        or len(bytes.fromhex(repeats[0]["sha256"])) != 32
    ):
        raise ValueError("The two host tables disagree or are missing")
    for item in repeats:
        _after_lock("02", item["receivedAt"])
    _after_lock("02", report["hostDailyCapturedAt"])
    _after_lock("02", report["projectMonthlyCapturedAt"])
    combined, project = report["listedDomainsPv"], report["wholePropertyPv"]
    if (
        report["totalDomainCount"] != 2
        or report["listedDomainCount"] != report["totalDomainCount"]
        or combined != report["domainReportPv"]
        or not pv < combined < project
        or combined - project != report["allDomainsMinusProperty"]
    ):
        raise ValueError("Do not combine domains or substitute the larger project total")
    source = report["receipt"]
    paths = set(source["templatePaths"])
    if (
        len(paths) != 11
        or "index.html" not in paths
        or [s["at"][:10] for s in source["templates"]] != ["2026-10-31", "2026-11-30", "2026-12-27"]
        or any(
            r["unconfirmed"]
            or r["scriptSeen"] != r["sitemapURLs"]
            or r["sitemapURLs"] != len(paths)
            for r in source["templates"]
        )
    ):
        raise ValueError("Tracker inclusion evidence changed")
    return {
        name: cold_replay.observation(host, False, pv, locked[host][name])
        for name in ("primary", "challenger")
    }


def publisher(report, locked):
    """Two half-month totals corroborate one plugin, not a conflicting chart."""
    host = report["host"]
    intervals = report["intervals"]
    expected = [
        ("2026-11-01 00:00:00", "2026-11-30 23:59:59"),
        ("2026-11-01 00:00:00", "2026-11-15 23:59:59"),
        ("2026-11-16 00:00:00", "2026-11-30 23:59:59"),
    ]
    if (
        host != "blog.ybyq.wang"
        or report["lock"] != cold_catalog.SOURCES["01"][0]
        or report["scope"] != "publisher-plugin"
        or report["timeZone"] is not None
        or report["coverage"] != "not-established"
        or locked[host]["primary"] is not None
        or locked[host]["challenger"] is not None
        or [(r["start"], r["end"]) for r in intervals] != expected
        or any(type(r["pv"]) is not int or r["pv"] <= 0 for r in intervals)
        or intervals[0]["pv"] != report["monthPV"]
        or sum(r["pv"] for r in intervals[1:]) != report["monthPV"]
    ):
        raise ValueError("Keep the original abstention and plugin scope")
    for row in intervals:
        _after_lock("01", row["at"])
    other = report["separateSource"]
    totals = other["visibleTotals"]
    if (
        totals["2026-12-01"] - totals["2026-11-01"] != other["november1ToDecember1"]
        or totals["2026-11-30"] - totals["2026-10-31"] != other["october31ToNovember30"]
        or report["monthPV"] in (other["november1ToDecember1"], other["october31ToNovember30"])
    ):
        raise ValueError("Conflicting source differences must remain visible")
    return dict(host=host, pluginTotal=report["monthPV"], estimate=None)


def products(locked, flags, product_lock):
    """Rebuild the two unscored product controls using the precommitted rule."""
    if (
        product_lock["formula"] != "v40-product"
        or product_lock["month"] != MONTH
        or product_lock["pairedSha256"] != cold_pairs.BATCHES["04"]
        or product_lock["calibration"] != cold_reference.DIGEST
        or product_lock["modelSha256"]
        != sha256(Path(cold_product.__file__).read_bytes()).hexdigest()
        or set(product_lock["sites"]) != {"bimg.cc", "uni-halo.925i.cn"}
    ):
        raise ValueError("Product rule or population changed")
    for host, row in product_lock["sites"].items():
        site = locked[host]["site"]
        home = site["home"]
        if (
            site["icp"]
            or row["purpose"] is not flags[host]["purpose"]
            or home["homeSha256"] != flags[host]["sha256"]
            or cold_product.forecast(host, home, site["map"], row["purpose"]) != row["point"]
        ):
            raise ValueError("Changed control evidence or estimate")
    return product_lock["sites"]


def retrospective(locked, flags, actual):
    """Recheck *all* earlier sites for eligibility, including misses."""
    prior = list(cold_replay.previous_sites())
    seen = {host for host, *_ in prior}
    seen.update(host for host, row in locked.items() if row["site"])
    if set(flags) != seen:
        raise ValueError("Missing or extra archived product page")
    checks = []
    for host, row in locked.items():
        if row["site"] and flags[host]["sha256"] != row["site"]["home"]["homeSha256"]:
            raise ValueError("Mismatched capture")
    portal_host = "foldcraftlauncher.cn"
    site = locked[portal_host]["site"]
    prior.append((portal_host, "public", site["home"], site["map"], False, actual))
    for host, _, home, sitemap, _, truth in prior:
        flag = flags[host]
        if home["homeSha256"] != flag["sha256"]:
            raise ValueError("Changed homepage")
        product = cold_product.forecast(host, home, sitemap, flag["purpose"])
        if product:
            original = display(host, home, sitemap, cold_reference.peers(host))
            checks.append(
                dict(
                    host=host,
                    actual=truth,
                    original=original["estimate"],
                    product=product["estimate"],
                )
            )
    return checks


def verify():
    data = _pinned(PUBLIC, "bd8c4cd6bbc3c7f58b9fe3591cfa79856a270dcc07ab161d4e1bd47e2dac8843")
    flags = _pinned(PURPOSE, "eb2c29c65e48ec5af2ba7874f673c1bb6c660a403cce4002f0cb5bf1bca8ded0")
    product_lock = _pinned(
        PRODUCT_LOCK, "bbae339e77b94cca57b1d7b9c423e5a9d2dbe5d0c17e7386ff898f5a4b808e1d"
    )
    locked = cold_pairs.locks()
    outcomes = {data["portal"]["host"], data["publisher"]["host"], "www.gcoulu.cn"}
    missing = data["missing"]
    if (
        data["month"] != MONTH
        or flags["month"] != MONTH
        or set(missing) != locked.keys() - outcomes
        or MONTH in missing["jinxin.me"]["monthly"]["monthLabels"]
    ):
        raise ValueError("Every pre-registered host needs a distinct outcome")
    _after_lock("03", missing["jinxin.me"]["monthly"]["checkedUTC"])
    for host in product_lock["sites"]:
        for check in missing[host]["checks"]:
            _after_lock("04", check["checkedUTC"])
    return dict(
        publicHost=portal(data["portal"], locked),
        plugin=publisher(data["publisher"], locked),
        unscored=products(locked, flags["sites"], product_lock),
        retrospective=retrospective(locked, flags["sites"], data["portal"]["domainPv"]),
    )


if __name__ == "__main__":
    for name, rows in verify().items():
        print(name, rows)
