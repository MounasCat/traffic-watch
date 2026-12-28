"""A single opt-in information page from a validated same-origin sitemap."""

import re
from urllib.error import HTTPError
from urllib.parse import unquote, urlsplit

from lxml import html

from .sitemap_month import homepage

# Match literal URLs, not decoded paths. Never accept a search, encoded
# separator, fragment, redirect parameter, protocol-relative URL or port.
_INFO = re.compile(
    r"(?P<dirs>(?:[a-z]{2,12}/){0,3})"
    r"(?P<label>traffic|analytics|stats|statistics|uses|(?:[a-z]+-){0,3}tools)"
    r"(?:/|\.html)?"
)
_USER_AGENT = "TrafficWatch"


def permits_links(tree):
    return not tree.xpath("//base[@href]") and not any(
        re.search(r"\b(?:nofollow|none)\b", tag.get("content", ""), re.I)
        for tag in tree.xpath("//meta[@name]")
        if tag.get("name", "").lower() in ("robots", _USER_AGENT.lower())
    )


def candidate(host, locations):
    """Prefer a statistics page over a tools list. Never synthesize an address."""
    origin = f"https://{homepage(host)}/"
    choices = []
    for address in locations:
        if not address.startswith(origin):
            continue
        match = _INFO.fullmatch(address[len(origin) :])
        if match:
            dirs = match["dirs"].split("/")
            # A tag archive can mention many unrelated dashboards.
            if {
                "tag",
                "tags",
                "category",
                "categories",
                "archives",
                "archive",
                "post",
                "posts",
                "article",
                "articles",
            } & set(dirs):
                continue
            secondary = match["label"] == "uses" or match["label"].endswith("tools")
            choices.append((secondary, "zh" not in dirs, len(dirs), address))
    return min(choices)[-1] if choices else None


def _plain_public_path(host, address):
    """Recognize the literal, unescaped HTTPS paths the collector can request."""
    root = f"https://{homepage(host)}/"
    if not address.startswith(root):
        return False
    path = address[len(root) :]
    # Check the original text. A URL parser drops an empty query delimiter
    # and may normalize control characters before the policy is evaluated.
    if path.startswith("/") or "//" in path:
        return False
    return bool(re.fullmatch(r"[a-zA-Z0-9_./-]*", path)) and not any(
        part in (".", "..") for part in path.split("/")
    )


def allowed(host, address, fetch):
    """Missing rules (404) are fine. Skip this optional fetch on ambiguous rules."""
    robots = f"https://{homepage(host)}/robots.txt"
    try:
        raw = fetch(robots)
    except HTTPError as exc:
        return exc.code == 404
    if len(raw) > 512_000 or raw.lstrip().startswith(b"<"):
        return False
    rules = raw.decode("utf-8-sig").splitlines()
    # Some hosted sites publish two wildcard groups. Reading only the
    # first can miss later exclusions. For this optional page we abstain on
    # any applicable exclusion, ambiguous pattern, delay or rate limit.
    path = urlsplit(address).path
    active = directives = False
    for line in rules:
        field, sep, value = line.partition("#")[0].partition(":")
        field, value = field.strip().lower(), value.strip()
        if field == "user-agent":
            if directives:
                active = False
            if not value:
                return False
            active |= value == "*" or value.lower() in _USER_AGENT.lower()
            directives = False
        elif field in ("allow", "disallow", "request-rate", "crawl-delay", "content-signal"):
            directives = True
            if not sep:
                return False
            if not active or not value:
                continue
            if field in ("request-rate", "crawl-delay"):
                return False
            if field == "content-signal" and re.search(
                r"(?:search|ai-input)\s*=\s*no", value, re.I
            ):
                return False
            if field == "disallow":
                # In robots.txt only * and the final $ have special meaning.
                # /*?* requires a literal question mark. Splitting at the first
                # star would block every homepage and sitemap on these blogs.
                # Continue scanning all groups for other exclusions.
                if value == "/*?*":
                    if not _plain_public_path(host, address):
                        return False
                    continue
                prefix = unquote(value.split("*", 1)[0].removesuffix("$"))
                if path.startswith(prefix):
                    return False
    return True


def dashboard_links(tree):
    """Allow display settings only. A filter must never become an unfiltered total."""
    if not permits_links(tree):
        return
    for node in tree.xpath(
        "//a[@href and not(ancestor::template) and not(ancestor-or-self::*[@hidden])]"
    ):
        if set(node.get("rel", "").lower().split()) & {"nofollow", "ugc", "sponsored"}:
            continue
        path, mark, query = node.get("href").partition("?")
        if mark:
            parts = query.split("&")
            names = {part.partition("=")[0] for part in parts}
            if len(parts) != len(names) or not set(parts) <= {
                "theme=light",
                "theme=dark",
                "page=1",
                "date=30day",
                "date=12month",
            }:
                continue
        # Only a rendered anchor can identify a share. Fetch monthly results
        # with our own verified host and date window, never the display settings.
        yield path


def mapped_links(host, locations, fetch):
    """Read one public HTML page. Only follow ordinary anchors with no filters."""
    address = candidate(host, locations)
    if not address or not allowed(host, address, fetch):
        return
    tree = html.fromstring(fetch(address), parser=html.HTMLParser(no_network=True))
    yield from dashboard_links(tree)


def counter_reader(fetch):
    """Apply provider rules to public dashboard requests in one live lookup.

    Cache only robots.txt, never headers, tokens or counter responses. Test
    and archive transports remain injectable without external HTTP calls.
    """
    rules = {}

    def robots(url):
        if url not in rules:
            try:
                rules[url] = fetch(url)
            except HTTPError as exc:
                if exc.code != 404:
                    raise
                rules[url] = b""
        return rules[url]

    def read(url, headers=None):
        parsed = urlsplit(url)
        if re.match(
            r"^/(?:analytics/(?:us|eu)/)?api/(?:share|websites)/", parsed.path
        ) or re.fullmatch(
            r"/(?:site/)?(?:about|traffic|census|stats|statistics|analytics)(?:/|[.]html|/index[.]html)?",
            parsed.path,
        ):
            host = homepage(parsed.netloc)
            if not allowed(host, url, robots):
                raise ValueError("Provider excludes public counter collection")
        return fetch(url, headers) if headers else fetch(url)

    return read
