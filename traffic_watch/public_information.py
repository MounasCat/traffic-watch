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
                prefix = unquote(value.split("*", 1)[0].removesuffix("$"))
                if path.startswith(prefix):
                    return False
    return True


def mapped_links(host, locations, fetch):
    """Read one public HTML page. Only follow ordinary anchors with no filters."""
    address = candidate(host, locations)
    if not address or not allowed(host, address, fetch):
        return
    tree = html.fromstring(fetch(address), parser=html.HTMLParser(no_network=True))
    if not permits_links(tree):
        return
    for node in tree.xpath("//a[@href and not(ancestor::template)]"):
        if set(node.get("rel", "").lower().split()) & {"nofollow", "ugc", "sponsored"}:
            continue
        path, mark, query = node.get("href").partition("?")
        if mark:
            parts = query.split("&")
            fields = {part.partition("=")[0] for part in parts}
            if len(parts) != len(fields) or not set(parts) <= {
                "theme=light",
                "theme=dark",
                "page=1",
                "date=30day",
            }:
                continue
        # The dashboard request is rebuilt using the requested hostname and
        # calendar boundaries, never display settings from the public link.
        yield path
