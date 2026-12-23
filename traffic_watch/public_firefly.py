"""Read an explicitly linked Firefly / Aemeath public analytics page.

The loader is inline. Its presence alone is never permission to request a
counter. Both pages must carry the same verified loader, and the public
dashboard must expose an ordinary link to the matching statistics provider.
"""

import re
from hashlib import sha256
from urllib.parse import urlsplit

from lxml import html

from .public_information import allowed, permits_links
from .sitemap_month import homepage

# The fields above the loader are per-site literals. The rest of the program
# must match the reviewed version byte for byte after CRLF normalization and
# outer whitespace removal. A changed script needs review. Never execute it.
_LOADER = "a34b0a44986281374ef8330791b51bc6034f380fff51ce93ca63efa971de9d32"
_SETTINGS = re.compile(
    r'\(function\(\)\{const websiteId = "([a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})";\n'
    r'const scriptUrl = "https://([a-z0-9.-]+)/script\.js";\n'
    r'const hostUrl = "(|https://[a-z0-9.-]+)";\n'
    r'const replaysScriptUrl = "(|https://[a-z0-9.-]+/recorder\.js)";\n'
    r"const collectWebVitals = (?:true|false);\n"
    r"const replaysEnabled = false;\n"
    r"const replaysSampleRate = (?:0(?:\.\d{1,6})?|1);\n"
    r'const replaysMaskLevel = "(?:strict|moderate)";\n'
    r"const replaysMaxDuration = \d{1,9};\n"
    r'const replaysBlockSelector = "";\n'
    r"const localPreview = false;"
)
_EXCLUDED = {"nofollow", "ugc", "sponsored"}


def installation(tree, host):
    if not permits_links(tree) or tree.xpath("//script[@data-website-id]"):
        return None
    nodes = tree.xpath(
        "//script[not(@src) and not(ancestor::template) and contains(.,'fireflyAnalyticsSrc')]"
    )
    if len(nodes) != 1 or set(nodes[0].attrib) - {"data-swup-ignore-script"}:
        return None
    code = (nodes[0].text or "").replace("\r\n", "\n")
    match = _SETTINGS.match(code)
    if not match or sha256(code[match.end() :].strip().encode()).hexdigest() != _LOADER:
        return None
    tracker, server, remote, replay = match.groups()
    if server != "cloud.umami.is" and not server.endswith("." + homepage(host)):
        return None
    if remote and remote != "https://" + server:
        return None
    if replay and replay != "https://" + server + "/recorder.js":
        return None
    return homepage(server), tracker


def _anchors(tree):
    for node in tree.xpath(
        ".//a[@href and not(ancestor::template) and not(ancestor-or-self::*[@hidden])]"
    ):
        if not _EXCLUDED.intersection(node.get("rel", "").lower().split()):
            yield node.get("href")


def linked_dashboard(tree, host, fetch):
    installed = installation(tree, host)
    if not installed:
        return None
    root = "https://" + homepage(host)
    # This is a test for a link already on the homepage, never a path probe.
    paths = {
        href.removeprefix(root)
        for href in _anchors(tree)
        if href in {"/analytics", "/analytics/", root + "/analytics", root + "/analytics/"}
    }
    if len(paths) != 1:
        return None
    address = root + paths.pop()
    if not allowed(host, address, fetch):
        return None
    linked = html.fromstring(fetch(address), parser=html.HTMLParser(no_network=True))
    server, tracker = installed
    if installation(linked, host) != installed:
        return None
    panels = linked.xpath(
        "//*[@data-umami-dashboard and not(ancestor::template) and not(ancestor-or-self::*[@hidden])]"
    )
    if len(panels) != 1 or panels[0].get("data-ready") != "true":
        return None
    panel = panels[0]
    base = panel.get("data-api-base", "")
    if (
        server == "cloud.umami.is"
        and base
        not in (
            "https://cloud.umami.is/analytics/us",
            "https://cloud.umami.is/analytics/eu",
        )
    ) or (server != "cloud.umami.is" and base != "https://" + server):
        return None
    # Select an actual link. The share marker can reject a link but must
    # never be used to manufacture one. Reject conflicting regions or links.
    refs = {ref for ref in _anchors(linked) if "/share/" in ref}
    if len(refs) != 1:
        return None
    ref = refs.pop()
    if ref not in _anchors(panel):
        return None
    match = re.fullmatch(re.escape(base) + r"/share/([a-zA-Z0-9_-]{8,64})", ref)
    if not match or match[1] != panel.get("data-share-id") or urlsplit(ref).netloc != server:
        return None
    return server, match[1], tracker, ref


# The older deferred loader inserts one official script after window.load.
# A separate, reviewed module assigns its literal share URL to #umami-link.
# Only the two site-specific literals are removed before hashing. Do not
# treat a dashboard identifier, hidden script or fallback as a public link.
_DEFERRED = "e85a6bf1fd7cf36a502ea5593bef99f541740548c65b0f0d8b5c0864787c0610"
_WIDGET = "77e1d5f0869b3733ec5db4b5eacc6cc76ba920bbd832ad3bef5db3d6d16cd555"


def _reviewed(script, literal, marker, expected):
    code = (script.text or "").strip().replace("\r\n", "\n")
    return (
        code.count(literal) == 1
        and sha256(code.replace(literal, marker).encode()).hexdigest() == expected
    )


def deferred_dashboard(tree):
    """A literal installation and a widget that visibly publishes its link."""
    if not permits_links(tree) or tree.xpath("//script[@data-website-id]"):
        return None
    anchors = tree.xpath(
        "//*[@id='umami-link' and not(ancestor::template) and not(ancestor-or-self::*[@hidden])]"
    )
    if len(anchors) != 1 or anchors[0].tag != "a" or anchors[0].get("href") is not None:
        return None
    if _EXCLUDED.intersection(anchors[0].get("rel", "").lower().split()):
        return None
    loaders = tree.xpath(
        "//script[not(ancestor::template) and contains(.,'umami-analytics-script')]"
    )
    widgets = tree.xpath("//script[not(ancestor::template) and contains(.,'shareUrl')]")
    if len(loaders) != 1 or len(widgets) != 1:
        return None
    loader, widget = loaders[0], widgets[0]
    if loader.attrib or dict(widget.attrib) != {"type": "module"}:
        return None
    installed = re.search(
        r'setAttribute\("data-website-id", "([a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})"\)',
        loader.text or "",
    )
    published = re.search(
        r'shareUrl:"(https://cloud\.umami\.is/(?:analytics/(?:us|eu)/)?share/([A-Za-z0-9_-]{8,64}))"',
        widget.text or "",
    )
    if (
        not installed
        or not published
        or not _reviewed(loader, installed[1], "<website-id>", _DEFERRED)
        or not _reviewed(widget, published[1], "<share-url>", _WIDGET)
        or any("/share/" in href and href != published[1] for href in tree.xpath("//a/@href"))
    ):
        return None
    return "cloud.umami.is", published[2], installed[1], published[1]
