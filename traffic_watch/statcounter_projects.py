"""Check publicly linked Statcounter project aggregates and calendar projections.

The guest chart exposes a daily PV column. Its monthly visitors column is
not PV. The overlapping chart windows check stability, not independence.
No individual events, visitor lists or guest session state are required.
"""

import argparse
import json
import re
from calendar import monthrange
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path

from . import partial_prior, previous_month, rate_history
from .cn_external import read_source
from .cn_verified import point_metrics
from .io import json_bytes, write_json
from .nextfield import unique
from .signal_sources import STUDIES, load

INPUT = STUDIES / "statcounter-projects.json"
RESULTS = STUDIES / "statcounter-results.json"
SHA = "322a2a284e7491974c357620757394b7474ef5ada64a9f741d22eee467c72142"
TARGET = "2026-11"
CHART = "https://statcounter.com/p{}/summary/daily/?up-to-including={}"
COLUMNS = ["pageviews", "sessions", "returning-sessions", "visitors", "new-visitors"]


def end_of_month(key):
    year, month = map(int, key.split("-"))
    return date(year, month, monthrange(year, month)[1])


def daily(raw, start, stop):
    """Reconstruct the chart's date axis. Preserve explicit zeros and reject gaps."""
    payload = json.loads(raw, object_pairs_hook=unique)
    start, stop = map(date.fromisoformat, (start, stop))
    rows = payload["daily"]
    if (
        start > stop
        or not isinstance(rows, list)
        or payload["daily_keys"] != COLUMNS
        or payload["daily_start"] != start.isoformat()
        or len(rows) != (stop - start).days + 1
        or any("pageviews" in row for row in payload["monthly"])
    ):
        raise ValueError("Changed chart calendar or metric")
    result = {}
    for i, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != len(COLUMNS):
            raise ValueError("Malformed chart line")
        value = row[0]
        if isinstance(value, str) and re.fullmatch("[0-9]{1,12}", value):
            value = int(value)
        if type(value) is not int or value < 0:
            raise ValueError("Missing or invalid project PV")
        result[start + timedelta(days=i)] = value
    return result


def month_record(values):
    return dict(
        pageviews=sum(values),
        positiveDays=sum(v > 0 for v in values),
        daysSha256=sha256(json_bytes(values)).hexdigest(),
    )


def dates(start, end):
    for i in range((end - start).days + 1):
        yield start + timedelta(days=i)


def check_charts(project, prior, pid, cache):
    old = prior["series"]
    start = old["firstDay"]
    charts = [
        (old, "2026-10-31", old["rows"]),
        *((ref, ref["toDay"], ref["rowCount"]) for ref in project["sources"]),
    ]
    if [entry[1] for entry in charts] != ["2026-10-31", "2026-11-30", "2026-12-08"]:
        raise ValueError("Missing cutoff")
    earlier = {}
    for ref, end, n in charts:
        first, last = date.fromisoformat(start), date.fromisoformat(end)
        if (
            ref["url"] != CHART.format(pid, end)
            or ref.get("fromDay", start) != start
            or n != (last - first).days + 1
        ):
            raise ValueError("Changed public query")
        if cache is None:
            continue
        rows = daily(read_source(ref, cache), start, end)
        if any(rows.get(day) != value for day, value in earlier.items()):
            raise ValueError("Overlapping chart snapshots disagree")
        earlier = rows
    first = date.fromisoformat(start)
    if first.day != 1:
        first = end_of_month(start[:7]) + timedelta(days=1)
    expected = [d.isoformat()[:7] for d in dates(first, end_of_month(TARGET)) if d.day == 1]
    if list(project["months"]) != expected:
        raise ValueError("The archive must include every complete calendar")
    for key, row in project["months"].items():
        days = end_of_month(key).day
        if (
            type(row["pageviews"]) is not int
            or type(row["positiveDays"]) is not int
            or not 0 <= row["positiveDays"] <= days
            or row["pageviews"] < row["positiveDays"]
        ):
            raise ValueError("Impossible calendar")
        if (row["pageviews"] == 0) != (row["positiveDays"] == 0):
            raise ValueError("Inconsistent zero month")
        if cache:
            last = end_of_month(key)
            values = [earlier[d] for d in dates(last.replace(day=1), last)]
            if row != month_record(values):
                raise ValueError("PV changed")
    october = project["months"]["2026-10"]
    if (
        october["daysSha256"] != prior["daysSha256"]
        or october["pageviews"] != prior["reportedSum"]
        or october["positiveDays"] != prior["positiveDays"]
    ):
        raise ValueError("Prior month changed")
    # The model uses October 4–31. Without the raw chart, at most three
    # active days could fall before the window. The pinned projects are all
    # unambiguous even under that worst case.
    active = october["positiveDays"]
    if 7 <= active < 10:
        raise ValueError("Cannot establish support from this monthly aggregate")
    if cache:
        days = [earlier[date(2026, 10, i)] for i in range(1, 32)]
        forecast = (
            previous_month.project(days)
            if min(days) > 0
            else partial_prior.project(dict(enumerate(days, 1)))
        )
        if (sum(v > 0 for v in days[3:]) >= 7) != (active >= 10):
            raise ValueError("Inconsistent weekday support")
        if forecast != prior["estimate"]:
            raise ValueError("October projection changed")


def pinned():
    if sha256(INPUT.read_bytes()).hexdigest() != SHA:
        raise ValueError("Changed public calendar archive")
    return load(INPUT)


def guest_project(slug, project, cache):
    for name, digest in project["locks"].items():
        if sha256((STUDIES / (name + ".json")).read_bytes()).hexdigest() != digest:
            raise ValueError("Changed prediction")
    prior = load(STUDIES / (slug + "-prior.json"))
    match = re.fullmatch(
        r"https://statcounter\.com/p([0-9]{6,10})/(?:summary/)?\?guest=1", project["source"]
    )
    if (
        not match
        or prior["source"] != project["source"]
        or prior["host"] != project["host"]
        or prior["month"] != TARGET
        or prior["scope"] != "public-project"
        or prior["timezone"] is not None
    ):
        raise ValueError("Expected the original guest report and scope")
    check_charts(project, prior, match[1], cache)
    return prior


def check_rates(slug, project):
    """All-zero months break the chain. Preserve them separately from missing dates."""
    counts = {k: r["pageviews"] for k, r in project["months"].items()}
    rows = []
    for key, pv in counts.items():
        pair = rate_history.forecast(counts, key)
        if key == TARGET and slug + "-rates" in project["locks"]:
            check = dict(
                host=project["host"], month=key, **(pair or {"previous": None, "blend": None})
            )
            if check != load(STUDIES / (slug + "-rates.json")):
                raise ValueError("The precommitted calendar forecasts differ")
        if pv > 0 and pair:
            rows.append(dict(host=project["host"], month=key, actual=pv, **pair))
    return rows


def summarize(rows):
    return {k: point_metrics(rows, k) for k in ("previous", "blend")}


def build(cache=None):
    public, november, by_host, cases = {}, [], {}, []
    for slug, project in pinned().items():
        prior = guest_project(slug, project, cache)
        host = project["host"]
        if host in public:
            raise ValueError("Duplicate property")
        rows = project["months"]
        # A whole calendar of zeroes could mean a disabled tracker. Keep the
        # observation in the study but abstain in the public lookup.
        public[host] = dict(
            provider="Statcounter",
            scope="counter-project",
            catalog=project["source"],
            timeZone=None,
            months={k: r["pageviews"] for k, r in rows.items() if r["pageviews"]},
            positiveDays={k: r["positiveDays"] for k, r in rows.items() if r["pageviews"]},
        )
        fixed = load(STUDIES / f"small-lock-{slug}-01.json")["sites"][host]
        # devexp is below the predeclared seven-active-day support floor.
        # Its auxiliary projections must not masquerade as automatic hits.
        november.append(
            dict(
                host=host,
                actual=rows[TARGET]["pageviews"],
                structure=(fixed["v36"] or {}).get("estimate"),
                revised=(fixed["capacity"] or {}).get("estimate"),
                weekday=prior["estimate"] if prior["positiveDays"] >= 10 else None,
                sensitivity=prior["estimate"],
                sidebar=load(STUDIES / "devexp-sidebar.json")["estimate"]
                if slug == "devexp"
                else None,
            )
        )
        trials = check_rates(slug, project)
        cases.extend(trials)
        by_host[host] = dict(
            months=len(rows),
            allPositive=sum(v["positiveDays"] == end_of_month(k).day for k, v in rows.items()),
            recordedZero=[k for k, r in rows.items() if r["pageviews"] == 0],
            **summarize(trials),
        )
    return public, dict(november=november, byHost=by_host, rolling=summarize(cases), cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache", type=Path, help="Original daily chart responses named by SHA-256"
    )
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    public, report = build(args.cache)
    if args.check:
        if load(RESULTS) != report:
            parser.error("Outdated public project evaluation")
    else:
        write_json(RESULTS, report)
    print(
        len(public), "projects", sum(len(v["months"]) for v in public.values()), "positive months"
    )
    print(report["rolling"])
