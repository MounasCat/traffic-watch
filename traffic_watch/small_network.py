"""Check two dated CLI runs without sending a request or storing share tokens."""

import argparse
from datetime import datetime
from hashlib import sha256

from . import small_current
from .cn_verified import point_metrics
from .signal_sources import STUDIES, load

LOG = STUDIES / "small-network.json"
LOG_SHA256 = "e555db1c62e6693be80d75e9944207f20ffc3e6b9f528ef10c19afe9c7af09aa"
RUN_SIZES = {"initial": 12, "recheck": 16}


def verify(records):
    # The earlier test used a smaller cohort and a different discovery rule.
    # Keep its network failure in the denominator, even after a successful rerun.
    if records.keys() != {"initial", "recheck"}:
        raise ValueError("Missing network pass")
    expected = {r["host"]: r for r in load(small_current.RESULTS)["rows"]}
    sites = {r["host"]: s for r, s in small_current.primary()}
    last = set()
    checks = {}
    initial_end = max((r["ended"] for r in records["initial"]), default="")
    for run, size in RUN_SIZES.items():
        items = records[run]
        if len(items) != size:
            raise ValueError("Incomplete dated network pass")
        tested = {r["host"] for r in items}
        if len(tested) != len(items) or not last <= tested <= expected.keys():
            raise ValueError("Repeated site, dropped failure, or unknown hostname")
        cases = []
        for result in items:
            h = result["host"]
            start, end = (datetime.fromisoformat(result[k]) for k in ("started", "ended"))
            if (
                not start.tzinfo
                or not end.tzinfo
                or start > end
                or start.date().isoformat() != "2026-12-23"
                or (run == "recheck" and start <= datetime.fromisoformat(initial_end))
                or end.date().isoformat() != "2026-12-23"
            ):
                raise ValueError("Invalid verification time")
            if set(result) - {
                "host",
                "started",
                "ended",
                "method",
                "estimate",
                "responses",
                "reason",
                "priorSha256",
            }:
                raise ValueError("Unexpected field in network report")
            if not result["responses"] or any(
                code not in (200, 404, "gaierror") for code in result["responses"]
            ):
                raise ValueError("No homepage response recorded")
            if run == "recheck":
                if (
                    result.get("method") != expected[h]["method"]
                    or result.get("estimate") != expected[h]["estimate"]
                ):
                    raise ValueError("Live and replayed forecasts differ")
                pair, _ = small_current.october(h, sites[h])
                if result["method"] == "home-structure":
                    if result.get("priorSha256"):
                        raise ValueError("Unexpected claim of a prior")
                elif not pair or result.get("priorSha256") != [
                    pair[k]["sha256"] for k in ("stats", "daily")
                ]:
                    raise ValueError("Final October response hashes disagree")
            if result.get("estimate") is None and not result.get("reason"):
                raise ValueError("Missing failure reason")
            cases.append(
                dict(host=h, actual=expected[h]["actual"], estimate=result.get("estimate"))
            )
        last = tested
        checks[run] = point_metrics(cases, "estimate")
    return checks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Verify the published, dated log offline"
    )
    parser.parse_args()
    if sha256(LOG.read_bytes()).hexdigest() != LOG_SHA256:
        parser.error("Network log changed")
    record = load(LOG)
    checks = verify(record["runs"])
    if checks != record["checks"]:
        parser.error("Changed network results")
    print(checks)
