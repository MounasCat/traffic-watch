"""Read an explicitly linked public Umami report in the local URL-only CLI."""

import json
import re
from datetime import timedelta
from urllib.parse import urlencode, urlsplit

from lxml import html

from .cn_months import TZ, period, verify_raw
from .sitemap_month import homepage


def dashboard(raw, host=None):
    # Require a unique pairing of a public link with a script served by the same host.
    tree = html.fromstring(raw, parser=html.HTMLParser(no_network=True))
    scripts = set()
    for script in tree.xpath("//script[@data-website-id][@src]"):
        if script.get("data-auto-track") == "false":
            continue
        domains = script.get("data-domains")
        if host and domains and host not in [s.strip() for s in domains.split(",")]:
            continue
        loc = urlsplit(script.get("src"))
        tracker = script.get("data-website-id")
        if loc.scheme == "https" and re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", tracker):
            scripts.add((loc.netloc, tracker))
            # Older hosted installations use this one script URL with modern
            # cloud.umami.is dashboards. Never transfer a share between origins.
            if loc.geturl() == "https://analytics.umami.is/script.js":
                scripts.add(("cloud.umami.is", tracker))
    hits = set()
    for ref in tree.xpath("//a/@href"):
        match = re.fullmatch(
            r"https://([a-z0-9.-]+)(/analytics/(?:us|eu))?"
            r"/share/([a-zA-Z0-9_-]{1,128})(?:/[a-zA-Z0-9._-]+)?"
            r"(?:\?theme=(?:light|dark))?",
            ref,
        )
        if not match:
            continue
        server, region, share = match.groups()
        if region and server != "cloud.umami.is":
            continue
        for domain, tracker in scripts:
            if server == domain:
                hits.add((homepage(server), share, tracker, ref))
    return next(iter(hits)) if len(hits) == 1 else None


class _IncompleteMonth(ValueError):
    """A verified public counter returned incomplete days or a conflicting sum."""


def _panel_days(key, url, headers, host, fetch):
    start, n = period(key)
    params = dict(
        hostname=host,
        startAt=int(start.timestamp() * 1000),
        endAt=int((start + timedelta(days=n)).timestamp() * 1000) - 1,
    )
    stats = json.loads(fetch(url + "stats?" + urlencode(params), headers))
    daily = json.loads(
        fetch(
            url + "pageviews?" + urlencode(dict(params, unit="day", timezone=TZ.key)),
            headers,
        )
    )
    try:
        return verify_raw(key, stats, daily)["days"]
    except ValueError as err:
        raise _IncompleteMonth from err


def measure(host, raw, fetch, month="2026-11", *, allow_previous=False):
    """Read only one hostname. Never combine aliases on a newly encountered site."""
    period(month)
    found = dashboard(raw, host)
    if not found:
        return None
    server, share, tracker, ref = found
    base = "https://" + server
    prefixes = ("/analytics/us", "/analytics/eu") if server == "cloud.umami.is" else ("",)
    if urlsplit(ref).path.startswith("/analytics/"):
        prefixes = (urlsplit(ref).path.split("/share/")[0],)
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
        url = api + "websites/" + tracker + "/"
        if not domain:
            # Some public panels omit the domain from the share descriptor.
            # Require the dashboard's own website metadata to bind the host.
            website = json.loads(fetch(url.rstrip("/"), headers))
            if not isinstance(website, dict) or website.get("domain") != host:
                return None

        try:
            days = _panel_days(month, url, headers, host, fetch)
        except _IncompleteMonth:
            # One extra pair of requests is allowed only on the already verified
            # public panel. Never fall back on permission or transport errors.
            if not allow_previous or month != "2026-11":
                raise
            from .previous_month import forecast

            return forecast(host, _panel_days("2026-10", url, headers, host, fetch), ref)
        return dict(host=host, month=month, timezone=TZ.key, source=ref, pageviews=sum(days))
    return None
