"""Static, strictly bound analytics metadata for publicly rendered components.

All inputs are ordinary HTML or literal JSON. Do not evaluate scripts, fetch
runtime code or infer a public dashboard from a site's tracker identifier.
"""

import json
import re
from urllib.parse import urlsplit


def _literal(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Ambiguous configuration")
    return result


def _json(value):
    try:
        return json.loads(value, object_pairs_hook=_literal)
    except (ValueError, RecursionError):
        return None


def widget_links(tree):
    """A site's enabled widget names an actual share URL and an installed script."""
    for node in tree.xpath("//head/meta[@name and @content]"):
        if not re.fullmatch(r"(?:[a-z0-9-]+-)?umami-config", node.get("name"), re.I):
            continue
        raw = node.get("content")
        if len(raw) > 8192:
            continue
        config = _json(raw)
        if not isinstance(config, dict) or config.get("enabled") is not True:
            continue
        keys = ("websiteId", "scriptUrl", "shareUrl", "shareId", "baseUrl")
        if not all(isinstance(config.get(k), str) and config[k] for k in keys):
            continue
        tracker, script, ref, share, base = (config[k] for k in keys)
        if not re.fullmatch(r"https://[a-z0-9.-]+", base) or not script.startswith(base + "/"):
            continue
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", share):
            continue
        if ref.rstrip("/") != f"{base}/share/{share}":
            continue
        if tree.xpath(
            "//script[@src=$src and @data-website-id=$tracker and not(ancestor::template)]",
            src=script,
            tracker=tracker,
        ):
            yield ref


def _components(tree):
    # Accept only JSON Flight records with a React component props object.
    # An unrelated string in an article or a JS expression cannot create it.
    for node in tree.xpath("//script[not(@src) and not(ancestor::template)]"):
        text = (node.text or "").strip()
        if len(text) > 131_072 or "data-website-id" not in text:
            continue
        match = re.fullmatch(r"self\.__next_f\.push\((\[.*\])\);?", text, re.S)
        if not match:
            continue
        payload = _json(match[1])
        if (
            not isinstance(payload, list)
            or len(payload) != 2
            or type(payload[0]) is not int
            or payload[0] != 1
            or not isinstance(payload[1], str)
        ):
            continue
        for line in payload[1].splitlines():
            key, _, value = line.partition(":")
            if not re.fullmatch("[0-9a-f]{1,10}", key):
                continue
            pending = [_json(value)]
            while pending:
                current = pending.pop()
                if isinstance(current, dict):
                    pending.extend(current.values())
                elif isinstance(current, list):
                    if (
                        len(current) == 4
                        and current[0] == "$"
                        and isinstance(current[1], str)
                        and re.fullmatch(r"\$L[0-9a-f]{1,10}", current[1])
                        and isinstance(current[3], dict)
                    ):
                        yield current[3]
                    pending.extend(current)


def cloud_installation(tree, host):
    """Reject conflicting installations, including disabled or unrecognized ones."""
    tracked = [props for props in _components(tree) if "data-website-id" in props]
    if not tracked or any(props != tracked[0] for props in tracked):
        return None
    props = tracked[0]
    if set(props) != {"src", "data-website-id", "async", "defer"}:
        return None
    scripts = set(next_scripts(tree, host, official=True))
    if len(scripts) == 1 and next(iter(scripts))[0] == "cloud.umami.is":
        return scripts
    return None


def next_scripts(tree, host, *, official=False):
    """Require preload plus corresponding Next.js props and an exact domain binding."""
    if not host:
        return
    scripts = set(tree.xpath('//head/link[@rel="preload" and @as="script"]/@href'))
    if not scripts:
        return
    for props in _components(tree):
        src = props.get("src")
        if not isinstance(src, str) or src not in scripts:
            continue
        if not re.fullmatch(r"https://[a-z0-9.-]+/[a-zA-Z0-9/_.-]+", src):
            continue
        to = urlsplit(src)
        tracker = props.get("data-website-id")
        if (
            not isinstance(tracker, str)
            or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", tracker)
            or to.path.endswith("/recorder.js")
            or props.get("data-auto-track") not in (None, True, "true", "$undefined")
            or props.get("data-host-url") not in (None, "https://" + to.netloc, "$undefined")
        ):
            continue
        explicit = props.get("data-domains")
        if explicit is not None and explicit != host:
            continue
        if props.get("strategy") == "afterInteractive" and explicit == host:
            yield to.netloc, tracker
        elif (
            (
                to.netloc.endswith("." + host)
                or (
                    official
                    and src == "https://cloud.umami.is/script.js"
                    and set(props) == {"src", "data-website-id", "async", "defer"}
                )
            )
            and props.get("async") is True
            and props.get("defer") is True
        ):
            yield to.netloc, tracker
