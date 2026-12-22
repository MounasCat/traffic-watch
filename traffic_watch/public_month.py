"""Read an explicitly linked public Umami report in the local URL-only CLI."""

import json
import re
from datetime import timedelta
from urllib.parse import urlencode, urlsplit

from lxml import html

from .cn_months import TZ, period, verify_raw
from .sitemap_month import homepage


def dashboard(raw):
    # Require a unique pairing of a public link with a script served by the same host.
    tree = html.fromstring(raw, parser=html.HTMLParser(no_network=True))
    scripts = set()
    for script in tree.xpath("//script[@data-website-id][@src]"):
        loc = urlsplit(script.get("src"))
        tracker = script.get("data-website-id")
        if loc.scheme == "https" and re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", tracker):
            scripts.add((loc.netloc, tracker))
    hits = set()
    for ref in tree.xpath("//a/@href"):
        match = re.fullmatch(
            r"https://([a-z0-9.-]+)/share/([a-zA-Z0-9_-]{1,128})(?:/[a-zA-Z0-9._-]+)?", ref
        )
        if not match:
            continue
        server, share = match.groups()
        for domain, tracker in scripts:
            if server == domain:
                hits.add((homepage(server), share, tracker, ref))
    return next(iter(hits)) if len(hits) == 1 else None


def measure(host, raw, fetch, month="2026-11"):
    """Read only one hostname. Never combine aliases on a newly encountered site."""
    start, n = period(month)
    found = dashboard(raw)
    if not found:
        return None
    server, share, tracker, ref = found
    base = "https://" + server
    prefixes = ("/analytics/us", "/analytics/eu") if server == "cloud.umami.is" else ("",)
    for prefix in prefixes:
        api = base + prefix + "/api/"
        try:
            meta = json.loads(fetch(api + "share/" + share))
        except (ValueError, OSError):
            continue
        if not isinstance(meta, dict) or meta.get("websiteId") != tracker:
            continue
        domain = meta.get("domain") or (meta.get("website") or {}).get("domain")
        if domain and domain != host:
            return None
        # Ephemeral public dashboard context. Never persist it or send it to another origin.
        token = meta.get("token")
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9._~-]{1,8192}", token):
            return None
        headers = {"x-umami-share-context": "1", "x-umami-share-token": token}
        params = dict(
            hostname=host,
            startAt=int(start.timestamp() * 1000),
            endAt=int((start + timedelta(days=n)).timestamp() * 1000) - 1,
        )
        url = api + "websites/" + tracker + "/"
        stats = json.loads(fetch(url + "stats?" + urlencode(params), headers))
        daily = json.loads(
            fetch(
                url + "pageviews?" + urlencode(dict(params, unit="day", timezone=TZ.key)), headers
            )
        )
        record = verify_raw(month, stats, daily)
        return dict(
            host=host, month=month, timezone=TZ.key, source=ref, pageviews=sum(record["days"])
        )
    return None
