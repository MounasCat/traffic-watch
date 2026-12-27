"""Bounded, same-origin XML discovery for the local metadata collector."""

import re
from enum import Enum

_STANDARD = re.compile(r"/(?:[a-zA-Z0-9_-]+/)*sitemap[a-zA-Z0-9_-]*\.xml")
# Post, page and taxonomy files come from an index. Never guess plugin
# endpoints or treat an arbitrary link in robots.txt as a fetch instruction.
_CMS_CHILD = re.compile(
    r"/(?:sitemaps/(?:categories|docsme|list-pages|pages|posts|tags)-[1-9][0-9]{0,3}"
    r"|wp-sitemap-(?:posts-(?:post|page)|taxonomies-(?:category|post_tag)|users)-[1-9][0-9]{0,3}"
    r"|(?:category|page|post|post_tag|author)-sitemap[0-9]{0,4})\.xml"
)
_DEFAULT = ("/sitemap.xml", "/sitemap-index.xml")
_ADVERTISED = (*_DEFAULT, "/sitemap_index.xml", "/wp-sitemap.xml")


class Scope(Enum):
    """V37 snapshots retain the original four-child contract."""

    STANDARD = 4
    CMS = 8

    def accepts(self, host, url, *, entry=False):
        prefix = f"https://{host}"
        if not isinstance(url, str) or not url.startswith(prefix + "/"):
            return False
        path = url[len(prefix) :]
        if self is Scope.CMS:
            if len(path) > 256:
                return False
            if entry:
                return path in _ADVERTISED
            if _CMS_CHILD.fullmatch(path):
                return True
        return bool(_STANDARD.fullmatch(path))

    def entries(self, host, robots):
        """At most two probes, even when multiple sitemap hints are advertised."""
        root = f"https://{host}"
        if self is Scope.CMS:
            for line in robots.decode("utf-8-sig").splitlines():
                name, _, value = line.partition("#")[0].partition(":")
                url = value.strip()
                if name.strip().lower() == "sitemap" and self.accepts(host, url, entry=True):
                    yield url
                    if url != root + _DEFAULT[0]:
                        yield root + _DEFAULT[0]
                        return
                    yield root + _DEFAULT[1]
                    return
        for path in _DEFAULT:
            yield root + path
