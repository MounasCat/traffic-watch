"""Extract and replay public, label-free homepage and sitemap summaries offline.

A capture records when the homepage was fetched. AS_OF only limits publication
dates in the features. It cannot turn a later capture into a historical page.
"""

import argparse
import json
import re
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from lxml import etree, html

from .sitemap_month import homepage, read_maps, structure
from .sitemap_scope import Scope
from .small_site import AS_OF, home_signals, validate_home

_ICP = re.compile(
    r"[京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘陇晋蒙陕吉闽贵粤青藏川宁琼蜀黔滇]"
    r"(?:ICP备|ICP证|ICP经营许可证)第?\d{5,12}号",
    re.I,
)
_MAP_KEYS = {"links", "homeSha256", "pages", "content", "directories", "documents"}


def _filing(raw: bytes, *, legacy=False) -> bool:
    # A visible ICP-style string is a scope hint, not a registry verification.
    tree = html.document_fromstring(raw, parser=html.HTMLParser(encoding="utf-8", no_network=True))
    text = tree.xpath(
        "//body//text()[not(ancestor::script or ancestor::style or ancestor::noscript "
        "or ancestor::template or ancestor::svg)]"
    )
    # The first five public batches predate support for Gansu's 陇 prefix.
    # Replay those frozen flags without changing any recorded estimates.
    matches = _ICP.finditer(re.sub(r"\s+", "", "".join(text)))
    return any(not legacy or not match[0].startswith("陇") for match in matches)


def _origin(host: str, captured_at: str) -> None:
    if not isinstance(host, str) or homepage(host) != host:
        raise ValueError("Expected a normalized HTTPS hostname")
    if not isinstance(captured_at, str) or not re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", captured_at
    ):
        raise ValueError("Expected a UTC capture timestamp")
    if datetime.fromisoformat(captured_at).date() < AS_OF:
        raise ValueError("Capture precedes the reference month end")


def extract_site(
    host: str,
    raw: bytes,
    documents: dict[str, bytes],
    captured_at: str,
    *,
    scope=Scope.STANDARD,
    legacy_filing=False,
) -> dict:
    """Replay the entry XML followed by its children. Pass {} when a map is unavailable."""
    _origin(host, captured_at)
    home = home_signals(raw, host)
    sitemap = None
    if documents:
        if len(documents) > scope.value + 1:
            raise ValueError("Too many sitemap documents")
        for i, url in enumerate(documents):
            if not scope.accepts(host, url, entry=i == 0):
                raise ValueError("Expected a same-origin HTTPS sitemap")
        try:
            sitemap = read_maps(host, next(iter(documents)), documents.__getitem__, scope=scope)
        except (KeyError, etree.LxmlError) as err:
            raise ValueError("Incomplete or invalid sitemap") from err
        if len(sitemap["documents"]) != len(documents):
            raise ValueError("Unused sitemap document")
        sitemap.update(links=home["links"], homeSha256=home["homeSha256"])
        structure(sitemap)
    return {
        "home": home,
        "map": sitemap,
        "url": f"https://{host}/",
        "capturedAt": captured_at,
        "icp": _filing(raw, legacy=legacy_filing),
    }


def _digest(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value):
        raise ValueError("Invalid SHA-256")
    return value


def _read(cache: Path, digest: str) -> bytes:
    path = cache / _digest(digest)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected an original capture in the local cache")
    with path.open("rb") as source:
        raw = source.read(4_000_001)
    if len(raw) > 4_000_000 or sha256(raw).hexdigest() != digest:
        raise ValueError("Original capture exceeds the size limit or has changed")
    return raw


def _documents(host: str, sitemap: dict, digest: str, scope: Scope) -> dict[str, str]:
    if (
        not isinstance(sitemap, dict)
        or set(sitemap) not in (_MAP_KEYS, _MAP_KEYS | {"topics", "parents"})
        or sitemap["homeSha256"] != digest
        or not isinstance(sitemap["documents"], list)
        or not 1 <= len(sitemap["documents"]) <= scope.value + 1
    ):
        raise ValueError("Invalid sitemap fields or mixed homepage versions")
    structure(sitemap)
    docs = {}
    for doc in sitemap["documents"]:
        if not isinstance(doc, dict) or set(doc) != {"url", "sha256"}:
            raise ValueError("Unexpected sitemap reference")
        url = doc["url"]
        if not scope.accepts(host, url, entry=not docs):
            raise ValueError("Expected a same-origin HTTPS sitemap")
        if url in docs:
            raise ValueError("Duplicate sitemap document")
        docs[url] = _digest(doc["sha256"])
    return docs


def validate_site(
    host: str, row: dict, cache: Path | None = None, *, scope=Scope.STANDARD, legacy_filing=False
) -> None:
    """Reject extra fields, including target labels. Optionally replay original bytes."""
    if not isinstance(row, dict) or set(row) != {"home", "map", "url", "capturedAt", "icp"}:
        raise ValueError("Invalid site fields")
    _origin(host, row["capturedAt"])
    home, sitemap = row["home"], row["map"]
    if (
        row["url"] != f"https://{host}/"
        or type(row["icp"]) is not bool
        or not isinstance(home, dict)
    ):
        raise ValueError("Invalid homepage metadata")
    digest = _digest(home.get("homeSha256"))
    docs = _documents(host, sitemap, digest, scope) if sitemap is not None else {}
    validate_home(home, digest, sitemap)
    if cache is not None:
        originals = {url: _read(cache, key) for url, key in docs.items()}
        replay = extract_site(
            host,
            _read(cache, digest),
            originals,
            row["capturedAt"],
            scope=scope,
            legacy_filing=legacy_filing,
        )
        if replay != row:
            raise ValueError("Captured features do not match the originals")


def validate_snapshot(
    snapshot: dict, cache: Path | None = None, *, excluded=(), feed_only=True
) -> dict:
    """Reject duplicate and known hosts, including www aliases supplied via excluded."""
    if (
        not isinstance(snapshot, dict)
        or set(snapshot) != {"asOf", "sites"}
        or snapshot["asOf"] != AS_OF.isoformat()
        or not isinstance(snapshot["sites"], dict)
        or not snapshot["sites"]
    ):
        raise ValueError("Expected a nonempty, dated snapshot")
    seen = {host.removeprefix("www.") for host in excluded}
    hashes = set()
    counts = {"sites": 0, "feeds": 0, "maps": 0, "icp": 0}
    for host, row in snapshot["sites"].items():
        try:
            validate_site(host, row, cache)
            name = host.removeprefix("www.")
            home = row["home"]
            if name in seen or home["homeSha256"] in hashes:
                raise ValueError("Known host, alias or repeated homepage")
            seen.add(name)
            hashes.add(home["homeSha256"])
            feed = home["archive"] or home["datedDays"] >= 2
            if feed_only and not feed:
                raise ValueError("No archive or dated feed")
            counts["sites"] += 1
            counts["feeds"] += int(feed)
            counts["maps"] += int(row["map"] is not None)
            counts["icp"] += int(row["icp"])
        except ValueError as err:
            raise ValueError(f"{host} — {err}") from err
    return counts


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return result


def load_snapshot(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--cache", type=Path, help="Replay originals named by SHA-256")
    parser.add_argument("--include-undated", action="store_true", help="Audit all candidate pages")
    args = parser.parse_args()
    try:
        counts = validate_snapshot(
            load_snapshot(args.snapshot), args.cache, feed_only=not args.include_undated
        )
    except (OSError, ValueError, etree.LxmlError) as error:
        parser.error(str(error))
    print(json.dumps(counts))
