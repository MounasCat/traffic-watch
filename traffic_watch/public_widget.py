"""Identify an explicitly published analytics widget in the site's own code.

This optional local CLI path is intentionally narrow. It reads at most a public
repository descriptor and one known component, without credentials or redirects.
It never executes site scripts, downloads a repository or looks for secrets.
"""

import json
import re

from lxml import html

_PROJECT = re.compile(r"https://github\.com/([A-Za-z0-9-]{1,39}/[\w.-]{1,100})/?", re.ASCII)
_CHANNEL = re.compile(r"/_astro/UmamiStats\.[A-Za-z0-9_-]{1,80}\.js")
_SOURCE_LABELS = {
    "本站代码",
    "本站源码",
    "网站源码",
    "source code",
    "site source",
    "website source",
}
_COMPONENT = "src/components/widget/UmamiStats.svelte"


def source_project(raw):
    """Only use one homepage link labelled as the website's source."""
    if b"UmamiStats." not in raw:
        return None
    tree = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8", no_network=True))
    if tree.xpath("//base[@href]") or any(
        re.search(r"\b(?:nofollow|none)\b", tag.get("content", ""), re.I)
        for tag in tree.xpath("//meta[@name]")
        if tag.get("name", "").lower() == "robots"
    ):
        return None
    modules = tree.xpath("//astro-island[not(ancestor::template)]/@component-url")
    if len({m for m in modules if _CHANNEL.fullmatch(m)}) != 1:
        return None
    projects = set()
    for node in tree.xpath("//a[@href and not(ancestor::template)]"):
        match = _PROJECT.fullmatch(node.get("href"))
        if not match or match[1].split("/")[1] in (".", ".."):
            continue
        if set(node.get("rel", "").lower().split()) & {"nofollow", "ugc", "sponsored"}:
            continue
        labels = [node.text_content(), node.get("aria-label", ""), *node.xpath(".//img/@alt")]
        if _SOURCE_LABELS.intersection(label.strip().casefold() for label in labels):
            projects.add(match[1])
    return next(iter(projects)) if len(projects) == 1 else None


def linked_widget(host, raw, fetch):
    """Require a reciprocal binding and use the repository's public default branch."""
    project = source_project(raw)
    if not project:
        return None
    meta = json.loads(fetch("https://api.github.com/repos/" + project))
    if (
        not isinstance(meta, dict)
        or meta.get("private") is not False
        or meta.get("full_name") != project
        or meta.get("homepage") not in (f"https://{host}", f"https://{host}/")
        or meta.get("default_branch") not in ("main", "master")
    ):
        return None
    branch = meta["default_branch"]
    code = fetch(f"https://raw.githubusercontent.com/{project}/{branch}/{_COMPONENT}")
    if len(code) > 200_000:
        return None
    return code.decode("utf-8")
