"""An optional V41 size signal for a feed with no usable sitemap.

Read only navigation in the HTML used for the primary estimate. Never request
another page or use a view counter. A post count is a proxy for content size,
not evidence that any particular page was visited.
"""

import re
from hashlib import sha256
from math import log1p

from lxml import html

from . import cold_reference, small_capacity, small_site
from .sitemap_month import homepage

MODEL = "v41-inventory"
_ARCHIVE = re.compile(r"/(?:blog/)?(?:archives?|posts?|articles?|timeline)(?:/|\.html)?", re.I)
_COUNT = r"([1-9][0-9]{0,4})"
_LABEL = r"(?:文章|日志|博文|归档|归档文章|posts?|archives?|articles?)"
_TOTAL = re.compile(
    rf"(?:{_LABEL}[:：]?(?:{_COUNT}篇?|[(（]{_COUNT}[)）])|{_COUNT}篇?{_LABEL})", re.I
)
_PAGE = re.compile(r"/(page|pages|p)/([1-9][0-9]{0,3})(?:/|\.html)?", re.I)
_IGNORE = {"script", "template", "noscript", "style", "svg", "footer"}
_HIDDEN = re.compile(
    r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*(?:hidden|collapse))\s*(?:!important\s*)?(?:;|$)",
    re.I,
)
_COUNTER = re.compile(
    r"(?:^|[^a-z])(?:pv|uv|views?|pageviews?|visitors?|traffic|hits?|analytics|umami)(?:[^a-z]|$)",
    re.I,
)


def _ignored(node):
    return any(
        el.tag in _IGNORE
        or "hidden" in el.attrib
        or el.get("aria-hidden", "").strip().lower() == "true"
        or _HIDDEN.search(el.get("style", ""))
        or _COUNTER.search(el.get("class", "") + " " + el.get("id", ""))
        for el in (node, *node.iterancestors())
    )


def _path(href, root):
    # Only accept literal absolute or root-relative homepage links. Anchor
    # labels are page metadata. Nothing extracted here enters the fetcher.
    if href.startswith(root + "/"):
        return href[len(root) :]
    return href if href.startswith("/") else ""


def _pagination(pages, ends, size):
    """Consecutive links may show just the first few pages of a longer feed."""
    if not 3 <= size <= 100 or 2 not in pages:
        return None
    last = max(pages)
    if ends:
        if ends != {last}:
            return None
    elif last - 1 in pages or last < 4:
        return None
    # Avoid treating the last page as full. Never emit a fractional post.
    count = (last - 1) * size + (size + 1) // 2
    if count > 99_999:
        return None
    return dict(method="pagination", articles=count, lastPage=last, pageSize=size)


def extract(raw, host):
    """Return aggregate evidence only. Contradictory archive totals are unusable."""
    if len(raw) > 4_000_000 or not raw.strip() or homepage(host) != host:
        raise ValueError("Expected bounded HTML for the exact host")
    tree = html.document_fromstring(raw, parser=html.HTMLParser(encoding="utf-8", no_network=True))
    if tree.xpath("//base[@href]"):
        return None
    root = "https://" + host
    totals, pages, ends, routes = set(), set(), set(), set()
    for node in tree.xpath("//body//a[@href]"):
        path = _path(node.get("href") or "", root)
        archive = _ARCHIVE.fullmatch(path)
        page = _PAGE.fullmatch(path)
        if not (archive or page) or _ignored(node):
            continue
        # Refuse a label assembled from visible words and hidden digits.
        if any(
            _ignored(child)
            for child in node.iterdescendants()
            if isinstance(child.tag, str) and child.text
        ):
            continue
        label = "".join("".join(node.itertext()).split())
        if archive:
            match = _TOTAL.fullmatch(label)
            if match:
                totals.add(int(next(v for v in match.groups() if v)))
        elif page:
            last = "last" in node.get("rel", "").lower().split()
            if label == page[2] or (last and label.lower() in {"last", "尾页", "末页", "最后一页"}):
                routes.add(page[1].lower())
                pages.add(int(page[2]))
                if last:
                    ends.add(int(page[2]))
    if totals:
        return dict(method="archive", articles=totals.pop()) if len(totals) == 1 else None
    if len(routes) != 1:
        return None
    size = sum(
        not _ignored(a)
        for a in tree.xpath("//body//article[not(ancestor::article) and .//a[@href]]")
    )
    return _pagination(pages, ends, size)


def evidence(raw, host):
    return dict(homeSha256=sha256(raw).hexdigest(), inventory=extract(raw, host))


def check(record, home):
    if (
        not isinstance(record, dict)
        or set(record) != {"homeSha256", "inventory"}
        or record["homeSha256"] != home["homeSha256"]
    ):
        raise ValueError("Different homepage or inventory fields")
    item = record["inventory"]
    if item is None:
        return None
    if not isinstance(item, dict):
        raise ValueError("Expected an inventory record")
    n = item.get("articles")
    if type(n) is not int or not 1 <= n <= 99_999:
        raise ValueError("Invalid post count")
    if item == dict(method="archive", articles=n):
        return item
    size, last = item.get("pageSize"), item.get("lastPage")
    if (
        type(size) is not int
        or type(last) is not int
        or not 2 <= last <= 9_999
        or item != _pagination({2, last}, {last}, size)
    ):
        raise ValueError("Invalid last-page proxy")
    return item


def forecast(host, home, record, *, exclude=()):
    """Change only the missing size coordinate. Refit on the same V37 peers."""
    item = check(record, home)
    sparse, values = small_capacity.features(home)
    if not item or sparse or not home["links"] or home["datedDays"] < 2:
        return None
    pool = cold_reference.peers(host, exclude=exclude)
    peers = [p for p in pool.values() if not p.landing]
    if len(peers) < small_site.MIN_FEATURE_PEERS:
        return None
    model = small_site.fit(peers)
    if not model.columns[0]:
        return None
    values[0] = log1p(item["articles"])
    # Keep the missing directory feature missing. Clipping and imputation use
    # the training fold exclusively, as for sites with an actual XML map.
    return dict(model=MODEL, **item, estimate=round(model.predict(values)))
