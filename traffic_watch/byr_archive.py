"""Check historical website scope from the publisher's pre-redesign revision.

No website scripts execute. This reads immutable GitHub blob URLs, checks
their byte sizes and object identifiers, and looks for 51.LA integration.
Static marker absence does not rule out a dynamically injected tracker.
"""

import argparse
import re
import time
from hashlib import sha1, sha256
from urllib.request import Request, build_opener

from .counter_51 import PUBLIC, UA, RejectRedirect, read_manifest, require


def get(url):
    require(
        url.startswith("https://raw.githubusercontent.com/byrwiki/byrwiki/"), "Unexpected owner URL"
    )
    req = Request(url, headers={"User-Agent": UA})
    with build_opener(RejectRedirect()).open(req, timeout=30) as resp:
        require(resp.status == 200 and resp.url == url, "Unexpected status or redirect")
        raw = resp.read(200_001)
    require(len(raw) <= 200_000, "Oversized source")
    return raw


def check_code(row, raw):
    require(len(raw) == row["bytes"], "Archived byte length changed")
    # Git's blob object ID covers the type/size header and exact file bytes.
    header = f"blob {len(raw)}\0".encode()
    require(
        sha1(header + raw, usedforsecurity=False).hexdigest() == row["gitBlob"],
        "Archived blob changed",
    )
    found = bool(re.search(rb"51\.la|LA\.init|js-sdk-pro|LA_COLLECT", raw))
    require(found is row["match51"], "Unexpected tracker marker")


def check_basics(files):
    require(files["CNAME"].strip() == b"byr.wiki", "Missing canonical website")
    page = files["index.html"]
    require(
        PUBLIC["byr.wiki"][1].encode() in page
        and b"//sdk.51.la/js-sdk-pro.min.js" in page
        and b"LA.init(" in page,
        "Missing dashboard reference or tracker",
    )
    locations = re.findall(rb"<loc>([^<]*)</loc>", files["sitemap.xml"])
    require(
        locations == [b"http://byr.wiki/", b"http://byr.wiki/liuyan.html"],
        "Archived sitemap changed",
    )
    require(
        b"Copyright (c) 2016 BYR Wiki" in files["LICENSE"], "Archived project attribution changed"
    )


def verify(no_network=False):
    archive = read_manifest()["preRedesignArchive"]
    base = "https://raw.githubusercontent.com/byrwiki/byrwiki/" + archive["commit"] + "/"
    code = archive["siteCode"]
    require(
        len(code) == len({item["path"] for item in code}) == 15,
        "Incomplete archived code inventory",
    )
    require([r["path"] for r in code if r["match51"]] == ["index.html"], "Tracker scope changed")
    for path, info in archive["files"].items():
        require(info["url"] == base + path, "Invalid source citation")
    if no_network:
        print("Pre-redesign inventory checked. Add --download to inspect live GitHub blobs.")
        return
    local = {}
    for path, info in archive["files"].items():
        data = get(info["url"])
        require(sha256(data).hexdigest() == info["sha256"], "Archived citation changed")
        local[path] = data
        time.sleep(2)
    check_basics(local)
    for row in code:
        path = row["path"]
        if path not in local:
            local[path] = get(base + path)
            time.sleep(2)
        check_code(row, local[path])
    print("Checked 7 HTML documents and 8 scripts. Only index.html contains 51.LA markers.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--download", action="store_true")
    verify(no_network=not p.parse_args().download)
