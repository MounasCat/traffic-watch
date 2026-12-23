"""Replay Nextfield's public Cloudflare Zone page views for two UTC months.

The public view asks for a year. Its response on December 23 included 90 UTC
days. Only October and November have complete calendars. This is a zone, not a
hostname-bound browser counter. No visitor or country breakdown is retained.
"""

import argparse
import hashlib
import json
import re
from datetime import date, timedelta
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener

HOME = "nextfield.top"
PANEL = f"https://{HOME}/analytics"
URL = f"https://{HOME}/api/analytics?days=365"
REPO = "https://github.com/NextField-Files/nextfield/blob/8cc357a49c02ee4c523a171b329ddfcd06ee4be1"
METRIC = "pageViews"
SCOPE = "Cloudflare Zone"
PAIR_SHA = "023730db79b88de6dc880d358b2bad7808d4ec32be27953f45b1b29e917700ec"
CAPTURE_SHA = "b966e7fd8e471cee98afd20b30ecd81bde77ce405a9123ffd99562f855f106d6"
DATA = Path(__file__).resolve().parents[1] / "data/studies/nextfield-zone.json"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def digest(data):
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def parse(body):
    payload = json.loads(body, object_pairs_hook=unique)
    if payload.get("mode") != "live" or payload.get("range") != 365:
        raise ValueError("The public annual view is not live")
    days = {}
    for point in payload["daily"]:
        stamp = point["time"]
        if not re.fullmatch(r"\d{4}-\d\d-\d\d(?:T00:00:00(?:\.000)?Z)?", stamp):
            raise ValueError("Expected a UTC calendar day")
        day = stamp[:10]
        if day in days:
            raise ValueError("Duplicate daily point")
        days[day] = point[METRIC]
    return {
        "origin": URL,
        "mode": "live",
        "metric": METRIC,
        "scope": SCOPE,
        "timezone": "UTC",
        "start": payload["from"],
        "end": payload["to"],
        "updatedAt": payload["updatedAt"],
        "sha256": hashlib.sha256(body).hexdigest(),
        "total": payload["totals"][METRIC],
        "daily": days,
    }


def fetch():
    request = Request(URL, headers={"User-Agent": "TrafficWatch public aggregate verification"})
    with build_opener(NoRedirect()).open(request, timeout=25) as response:
        raw = response.read(550001)
    if len(raw) > 550000:
        raise ValueError("Response too large")
    return parse(raw)


def validate(data, archived=True):
    if any(
        data[k] != value
        for k, value in {
            "origin": URL,
            "mode": "live",
            "metric": METRIC,
            "scope": SCOPE,
            "timezone": "UTC",
        }.items()
    ):
        raise ValueError("Expected the public UTC Cloudflare Zone view")
    start, end = date.fromisoformat(data["start"]), date.fromisoformat(data["end"])
    if (end - start).days != 364 or data["updatedAt"][:10] != data["end"]:
        raise ValueError("Invalid window")
    daily = data["daily"]
    for day, value in daily.items():
        parsed = date.fromisoformat(day)
        if parsed.isoformat() != day or not start <= parsed <= end:
            raise ValueError("Day outside report window")
        if type(value) is not int or value < 0:
            raise ValueError("Bad daily page view count")
    if type(data["total"]) is not int or sum(daily.values()) != data["total"]:
        raise ValueError("Daily sum disagrees with the overall query total")
    first, stop = date(2026, 10, 1), date(2026, 12, 1)
    calendar = [(first + timedelta(days=i)).isoformat() for i in range((stop - first).days)]
    if any(daily.get(day, 0) <= 0 for day in calendar) or end < stop:
        raise ValueError("October and November must both be fully observed")
    selected = [[day, daily[day]] for day in calendar]
    if digest(selected) != PAIR_SHA:
        raise ValueError("The target dates differ from the original snapshot")
    if archived and digest(data) != CAPTURE_SHA:
        raise ValueError("Changed archive")
    return selected


def public_result(data, archived=True):
    pairs = validate(data, archived)
    months = {}
    for month in ["2026-10", "2026-11"]:
        days = [v for day, v in pairs if day.startswith(month)]
        months[month] = {"days": len(days), METRIC: sum(days)}
    return {
        "host": HOME,
        "source": PANEL,
        "query": URL,
        "metric": METRIC,
        "scope": SCOPE,
        "timezone": "UTC",
        "sourceCode": REPO + "/lib/analytics-server.ts#L35-L47",
        "clock": REPO + "/lib/analytics-data.ts#L45-L59",
        "publishedRoute": REPO + "/docs/analytics-deployment.md",
        "rawSha256": data["sha256"],
        "dailySha256": PAIR_SHA,
        "firstReported": min(data["daily"]),
        "lastReported": max(data["daily"]),
        "reportedDays": len(data["daily"]),
        "months": months,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--file", type=Path, default=DATA)
    source.add_argument(
        "--fetch", action="store_true", help="Only while the live window retains both months"
    )
    options = parser.parse_args()
    raw = (
        fetch() if options.fetch else json.loads(options.file.read_text(), object_pairs_hook=unique)
    )
    print(json.dumps(public_result(raw, not options.fetch), indent=2))
