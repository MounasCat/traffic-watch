"""Small-site snapshots must be replayable from local bytes without requests."""

import copy
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from traffic_watch.small_site import AS_OF
from traffic_watch.small_snapshot import (
    extract_site,
    load_snapshot,
    validate_site,
    validate_snapshot,
)


class SmallSnapshotTests(unittest.TestCase):
    host = "blog.example.org"
    at = "2026-12-23T10:20:00Z"
    entry = "https://blog.example.org/sitemap-index.xml"
    child = "https://blog.example.org/zh/sitemap-0.xml"
    html = (
        "<html><body><a href='/a'>一</a><a href='/b'>二</a>"
        "<time datetime='2026-11-15'>上月</time> 2026年11月25日 2026-12-01"
        "<footer>京ICP备20261234号-1</footer></body></html>"
    ).encode()

    def setUp(self):
        index = f"<sitemapindex><sitemap><loc>{self.child}</loc></sitemap></sitemapindex>"
        pages = (
            "<urlset>"
            "<url><loc>https://blog.example.org/a</loc></url>"
            "<url><loc>https://blog.example.org/b</loc></url>"
            "</urlset>"
        )
        self.docs = {self.entry: index.encode(), self.child: pages.encode()}
        self.row = extract_site(self.host, self.html, self.docs, self.at)
        self.data = {"asOf": AS_OF.isoformat(), "sites": {self.host: self.row}}

    def test_full_offline_replay(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch("socket.getaddrinfo", side_effect=AssertionError("Unexpected network access")),
        ):
            cache = Path(folder)
            for raw in (self.html, *self.docs.values()):
                (cache / sha256(raw).hexdigest()).write_bytes(raw)
            counts = validate_snapshot(self.data, cache)
            self.assertEqual(counts, {"sites": 1, "feeds": 1, "maps": 1, "icp": 1})
            self.assertEqual(self.row["home"]["daysSince"], 5)
            self.assertEqual(self.row["home"]["datedDays"], 2)
            self.row["map"]["pages"] += 1
            with self.assertRaisesRegex(ValueError, "originals"):
                validate_snapshot(self.data, cache)
            self.row["map"]["pages"] -= 1
            (cache / self.row["home"]["homeSha256"]).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "changed"):
                validate_snapshot(self.data, cache)

    def test_no_map(self):
        row = extract_site(self.host, b'<a href="/archives/">Archive</a>', {}, self.at)
        self.assertIsNone(row["map"])
        self.assertFalse(row["icp"])
        self.assertTrue(row["home"]["archive"])
        self.data["sites"][self.host] = row
        self.assertEqual(validate_snapshot(self.data)["feeds"], 1)
        self.data["sites"][self.host] = extract_site(self.host, b"<div>Home</div>", {}, self.at)
        with self.assertRaisesRegex(ValueError, "archive"):
            validate_snapshot(self.data)
        self.assertEqual(validate_snapshot(self.data, feed_only=False)["feeds"], 0)

    def test_schema_excludes_labels(self):
        for location in (
            self.row,
            self.row["map"],
            self.row["home"],
            self.row["map"]["documents"][0],
        ):
            with self.subTest(keys=list(location)):
                location["pageviews"] = 15
                with self.assertRaises(ValueError):
                    validate_site(self.host, self.row)
                del location["pageviews"]

    def test_origin_scope(self):
        for url in (
            "https://other.example.org/sitemap.xml",
            "http://blog.example.org/sitemap.xml",
            "https://blog.example.org/user.xml",
            self.child + "?x=2",
            self.child + "#frag",
        ):
            with self.subTest(url=url):
                docs = {url: self.docs[self.child]}
                with self.assertRaises(ValueError):
                    extract_site(self.host, self.html, docs, self.at)
                broken = copy.deepcopy(self.row)
                broken["map"]["documents"][1]["url"] = url
                with self.assertRaises(ValueError):
                    validate_site(self.host, broken)
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            extract_site(self.host, self.html, {self.entry: self.docs[self.entry]}, self.at)

    def test_mixed_capture_and_alias(self):
        with self.assertRaisesRegex(ValueError, "Known host"):
            validate_snapshot(self.data, excluded=["www." + self.host])
        row = copy.deepcopy(self.row)
        row["map"]["homeSha256"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "mixed"):
            validate_site(self.host, row)
        row = copy.deepcopy(self.row)
        row["capturedAt"] = "2026-11-02T03:00:00Z"
        with self.assertRaisesRegex(ValueError, "precedes"):
            validate_site(self.host, row)
        self.data["sites"]["example.org"] = extract_site("example.org", self.html, {}, self.at)
        with self.assertRaisesRegex(ValueError, "repeated"):
            validate_snapshot(self.data)

    def test_duplicate_json_and_path_escape(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "index.json"
            path.write_text('{"sites":{},"sites":{}}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                load_snapshot(path)
            self.row["map"]["documents"][0]["sha256"] = "../index.json"
            with self.assertRaisesRegex(ValueError, "SHA"):
                validate_snapshot(self.data, Path(folder))
