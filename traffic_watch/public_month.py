"""Read an explicitly linked public Umami report in the local URL-only CLI."""

import json
import re
from datetime import timedelta
from urllib.parse import urlencode, urljoin, urlsplit

from lxml import html

from .cn_months import TZ, period, verify_raw
from .public_components import cloud_installation, next_scripts, widget_links
from .public_information import mapped_links, permits_links
from .sitemap_month import homepage

# Some Astro themes build their public statistics widget after hydration.
# Read a narrowly scoped literal. Never execute JavaScript or guess a share ID.
_PUBLIC_SHARE = re.compile(
    r"""(?:[{,]\s*)(?:shareUrl|"shareUrl"|'shareUrl')\s*:\s*"""
    r"""(["'])(https://[a-z0-9.-]+/(?:analytics/(?:us|eu)/)?share/[^"'\\\s]{1,255})\1\s*[,}]"""
)


def public_links(tree, *, components=True):
    if components:
        yield from widget_links(tree)
    yield from tree.xpath("//a[not(ancestor::template)]/@href")
    for script in tree.xpath("//script[not(@src) and not(ancestor::template)]"):
        if script.get("type", "").lower() not in (
            "",
            "module",
            "text/javascript",
            "application/javascript",
        ):
            continue
        code = script.text or ""
        if "shareUrl" not in code:
            continue
        for match in _PUBLIC_SHARE.finditer(code):
            # A white-labelled stats widget may omit the vendor's name.
            # Its literal endpoint must agree with the dashboard origin.
            endpoint = re.escape("https://" + urlsplit(match[2]).netloc)
            if "umami" in code.lower() or re.search(
                rf"""[{{,]\s*endpoint\s*:\s*(['"]){endpoint}\1\s*[,}}]""", code
            ):
                yield match[2]


def linked_pages(raw, host):
    """Only accept literal same-origin information links present on the homepage."""
    root = "https://" + homepage(host) + "/"
    tree = html.fromstring(raw, parser=html.HTMLParser(no_network=True))
    if not permits_links(tree):
        return []
    pages = []
    for node in tree.xpath("//a[@href and not(ancestor::template)]"):
        if set(node.get("rel", "").lower().split()) & {"nofollow", "ugc", "sponsored"}:
            continue
        href = node.get("href")
        if re.fullmatch(
            rf"(?:{re.escape(root)}|/)?(?:about|stats|statistics|analytics)(?:/|\.html|/index\.html)?",
            href,
        ):
            pages.append(urljoin(root, href))
    return list(dict.fromkeys(pages))


def installations(tree, host, *, components=True):
    scripts = set(next_scripts(tree, host)) if components else set()
    for script in tree.xpath("//script[@data-website-id][@src and not(ancestor::template)]"):
        if script.get("data-auto-track", "").lower() == "false":
            continue
        domains = script.get("data-domains")
        if host and domains and host not in [s.strip() for s in domains.split(",")]:
            continue
        loc = urlsplit(script.get("src"))
        tracker = script.get("data-website-id")
        if (
            loc.scheme == "https"
            and not loc.path.endswith("/recorder.js")
            and re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", tracker)
        ):
            scripts.add((loc.netloc, tracker))
            # Older hosted installations use this one script URL with modern
            # cloud.umami.is dashboards. Never transfer a share between origins.
            if loc.geturl() == "https://analytics.umami.is/script.js":
                scripts.add(("cloud.umami.is", tracker))
    return scripts


def dashboard(raw, host=None, *, linked=None, components=True):
    """Pair a public link with a tracker on the homepage, never on a substitute page."""
    tree = html.fromstring(raw, parser=html.HTMLParser(no_network=True))
    scripts = installations(tree, host, components=components)
    if linked is not None:
        tree = html.fromstring(linked, parser=html.HTMLParser(no_network=True))
    return match_dashboard(scripts, public_links(tree, components=components))


def match_dashboard(scripts, refs):
    hits = {}
    for ref in refs:
        match = re.fullmatch(
            r"https://([a-z0-9.-]+)(/analytics/(?:us|eu))?"
            r"/share/([a-zA-Z0-9_-]{1,128})(?:/[a-zA-Z0-9._-]+)?/?"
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
                # The same share is often linked twice with a title suffix or
                # theme parameter. Different regions or trackers stay distinct.
                identity = (homepage(server), region, share, tracker)
                hits.setdefault(identity, (server, share, tracker, ref))
    return next(iter(hits.values())) if len(hits) == 1 else None


class _IncompleteMonth(ValueError):
    """A verified public counter returned incomplete days or a conflicting sum."""


class _EmptyPeriod(_IncompleteMonth):
    """No PV and no daily bins. Both regions may serve the same public descriptor."""


def _aggregates(key, url, headers, host, fetch):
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
    total = stats.get("pageviews")
    if isinstance(total, dict):
        total = total.get("value")
    if type(total) is int and total == 0 and daily.get("pageviews") == []:
        raise _EmptyPeriod("No recorded pageviews or daily bins")
    return stats, daily


def _prior(host, ref, url, headers, fetch):
    from . import partial_prior, previous_month

    stats, daily = _aggregates(previous_month.BEFORE, url, headers, host, fetch)
    try:
        days = verify_raw(previous_month.BEFORE, stats, daily)["days"]
    except ValueError:
        return partial_prior.forecast(host, stats, daily, ref)
    return previous_month.forecast(host, days, ref)


def _panel_days(key, url, headers, host, fetch):
    stats, daily = _aggregates(key, url, headers, host, fetch)
    try:
        return verify_raw(key, stats, daily)["days"]
    except ValueError as err:
        raise _IncompleteMonth from err


def _widget_links(code):
    # The source must expose the literal through a visible public anchor.
    # A config name or a credential alone never authorizes a dashboard.
    if not re.search(r"<a\s+[^>]{0,500}\bhref=\{shareLink\}", code):
        return
    if not re.search(r"\bshareLink\s*=\s*UMAMI_CONFIG\.shareUrl\s*;", code):
        return
    for match in _PUBLIC_SHARE.finditer(code):
        yield match[2]


def discover(host, raw, fetch, *, source_links=True, components=True, sitemap_links=None):
    """Discover a dashboard without searching a directory of share identifiers."""
    found = dashboard(raw, host, components=components)
    if not found:
        # A few publishers only advertise their statistics on an About page.
        # Follow at most one such page, only with an unambiguous installation
        # and no existing share. Never follow a chain or synthesize a URL.
        tree = html.fromstring(raw, parser=html.HTMLParser(no_network=True))
        scripts = installations(tree, host, components=components)
        if len({tracker for _, tracker in scripts}) != 1 or any(
            "/share/" in ref for ref in public_links(tree, components=components)
        ):
            return None
        if source_links:
            from .public_widget import linked_widget

            widget = linked_widget(host, raw, fetch)
            if widget is not None:
                return match_dashboard(scripts, _widget_links(widget))
        pages = linked_pages(raw, host)
        if pages:
            return dashboard(raw, host, linked=fetch(pages[0]), components=components)
        if sitemap_links and permits_links(tree):
            # No second page after following a homepage link. A sitemap is
            # only a list of possible public information pages, never a PV.
            return match_dashboard(scripts, mapped_links(host, sitemap_links(), fetch))
    return found


def hosted_dashboard(host, raw):
    """Recognize one directly linked Cloud share on a Next.js homepage.

    An official tracker may omit data-domains. Bind it to a host later using
    dashboard metadata. Never treat a preload alone as an installation.
    """
    tree = html.fromstring(raw, parser=html.HTMLParser(no_network=True))
    if not permits_links(tree) or tree.xpath("//script[@data-website-id]"):
        return None
    scripts = cloud_installation(tree, host)
    if not scripts:
        return None
    refs = set()
    for node in tree.xpath("//a[@href and not(ancestor::template)]"):
        href = node.get("href")
        if "/share/" not in href:
            continue
        if set(node.get("rel", "").lower().split()) & {"nofollow", "ugc", "sponsored"}:
            return None
        if not href.startswith("https://cloud.umami.is/"):
            return None
        refs.add(href)
    if len(refs) != 1 or any("/share/" in ref and ref not in refs for ref in public_links(tree)):
        return None
    return match_dashboard(scripts, refs)


def measure(
    host,
    raw,
    fetch,
    month="2026-11",
    *,
    allow_previous=False,
    prior_only=False,
    sitemap_links=None,
):
    """Read only one hostname. In prior-only mode never query the target period."""
    period(month)
    if prior_only and (month != "2026-11" or allow_previous):
        raise ValueError("Use exactly one forecast mode for the supported month")
    found = discover(host, raw, fetch, sitemap_links=sitemap_links) or hosted_dashboard(host, raw)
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

        allow_empty_retry = len(prefixes) == 2 and prefix == prefixes[0]
        try:
            if prior_only:
                return _prior(host, ref, url, headers, fetch)
            try:
                days = _panel_days(month, url, headers, host, fetch)
            except _IncompleteMonth as err:
                allow_empty_retry &= isinstance(err, _EmptyPeriod)
                if not allow_previous or month != "2026-11":
                    raise
                return _prior(host, ref, url, headers, fetch)
        except _EmptyPeriod:
            # A generic Cloud link can resolve in both regions. An empty US
            # series is not a valid estimate. Try EU only for that exact case,
            # beginning with a fresh public descriptor and host check.
            if allow_empty_retry:
                continue
            raise
        return dict(host=host, month=month, timezone=TZ.key, source=ref, pageviews=sum(days))
    return None
