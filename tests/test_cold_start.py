"""Counter isolation, explicitly scoped acquisition and out-of-sample replay."""

import json
import unittest
from copy import deepcopy
from hashlib import sha256
from unittest.mock import patch
from urllib.error import HTTPError

from traffic_watch import cold_reference as reference
from traffic_watch.cold_start import collect, fetch_document, forecast, landing, lookup, receipt
from traffic_watch.small_snapshot import extract_site


class CounterFreeTests(unittest.TestCase):
    host = "blog.example.org"
    root = "https://" + host + "/"
    html = (
        b"<html><body>2026-11-20 2026-11-21"
        b"<a href='/posts'>A</a><a href='/about'>B</a>"
        b"<a href='/stats'>Analytics</a><a href='https://example.net/'>Dashboard</a>"
        b"<script>window.total = 66789</script></body></html>"
    )

    def setUp(self):
        self.calls = []
        self.docs = {
            "robots.txt": b"User-agent: *\nAllow: /",
            "": self.html,
            "sitemap.xml": b"<urlset><url><loc>https://blog.example.org/posts</loc></url></urlset>",
        }

    def fetch(self, url):
        self.assertTrue(url.startswith(self.root))
        path = url.removeprefix(self.root)
        self.calls.append(path)
        if path not in self.docs:
            raise AssertionError("Unexpected request " + path)
        if self.docs[path] is None:
            raise HTTPError(url, 404, "", {}, None)
        return self.docs[path]

    def test_query_only_exclusion_keeps_plain_homepage_and_map(self):
        self.docs["robots.txt"] += b"\nDisallow: /admin/\nDisallow: /*?*\n"
        site = collect(self.host, self.fetch)["site"]
        self.assertEqual(self.calls, ["robots.txt", "", "sitemap.xml"])
        self.assertEqual(site["map"]["content"], 1)

        self.calls.clear()
        self.docs["robots.txt"] += b"Disallow: /sitemap\n"
        site = collect(self.host, self.fetch)["site"]
        self.assertEqual(self.calls, ["robots.txt", ""])
        self.assertIsNone(site["map"])

        self.calls.clear()
        self.docs["robots.txt"] += b"User-agent: *\nDisallow: /\n"
        with self.assertRaises(ValueError):
            collect(self.host, self.fetch)
        self.assertEqual(self.calls, ["robots.txt"])

    def test_no_archive_counter_ranking_or_extra_origin(self):
        with (
            patch("traffic_watch.small_capacity.panel", side_effect=AssertionError),
            patch("traffic_watch.sitemap_month.load", side_effect=AssertionError),
            patch("traffic_watch.public_month.measure", side_effect=AssertionError),
            patch("socket.getaddrinfo", side_effect=AssertionError),
        ):
            label, result = lookup(self.host, self.fetch)
        self.assertEqual(self.calls, ["robots.txt", "", "sitemap.xml"])
        self.assertIn("2026", label)
        self.assertEqual(result["model"], "structure-only")
        self.assertEqual(result["sites"], 31)
        self.assertLessEqual(result["low"], result["estimate"])
        self.assertGreaterEqual(result["high"], result["estimate"])

    def test_scope_and_hidden_numeric_values_do_not_change_point(self):
        direct = receipt(self.host, self.fetch)
        self.docs[""] = self.html.replace(b"66789", b"1").replace(
            b"</body>", "京ICP备20261234号-1</body>".encode()
        )
        other = receipt(self.host, self.fetch)
        self.assertNotEqual(direct["site"]["icp"], other["site"]["icp"])
        self.assertEqual(direct["prediction"], other["prediction"])
        for key in ("home", "map"):
            changed = deepcopy(direct["site"])
            changed[key]["pageviews"] = 2
            with self.assertRaises(ValueError):
                forecast(self.host, changed)

    def test_canonical_reference_and_family_exclusion(self):
        raw = reference.build()
        self.assertEqual(sha256(raw).hexdigest(), reference.DIGEST)
        self.assertEqual(reference.TABLE.read_bytes(), raw)
        peers = reference.peers(self.host)
        self.assertEqual(len(peers), 36)
        self.assertFalse({"pengs.top", "lailai.one"} & peers.keys())
        self.assertNotIn("blog.mtcacg.top", reference.peers("www.mtcacg.top"))
        self.assertIn("blog.mtcacg.top", reference.peers("xmtcacg.top"))
        self.assertEqual(len(reference.peers("another.github.io")), 36)
        with patch("traffic_watch.cold_reference.json.loads", wraps=json.loads) as read:
            held = reference.peers("blog.mtcacg.top", exclude=("2aran.com",))
            self.assertEqual(len(held), 34)
            self.assertEqual(read.call_count, len(held))

    def test_splash_is_literal_same_origin_and_one_hop(self):
        path = "CN/1000-123X/home.shtml"
        script = (
            '<script type="text/javascript">\n// landing\nwindow.location.href = "{}";</script>'
        )
        self.docs[""] = script.format(self.root + path).encode()
        self.docs[path] = self.html
        result = collect(self.host, self.fetch)
        self.assertEqual(self.calls, ["robots.txt", "", path, "sitemap.xml"])
        self.assertEqual(result["via"]["url"], self.root + path)
        self.assertEqual(result["site"]["home"]["homeSha256"], sha256(self.html).hexdigest())
        for url in (
            "https://example.net/index.html",
            "//elsewhere.com/home.htm",
            "/stats",
            "/index.html?url=1",
            "/index.html#go",
            "/CN/../index.html",
            "/index.htm%0a",
        ):
            self.assertIsNone(landing(self.host, script.format(url).encode()))
        self.assertIsNone(landing(self.host, self.docs[""] + b"<script>anything()</script>"))

    def test_visible_gansu_filing_is_metadata_and_old_locks_stay_reproducible(self):
        html = '<a href="https://beian.miit.gov.cn/">陇ICP备2023002645号</a>'
        self.docs[""] = self.html.replace(b"</body>", html.encode() + b"</body>")
        current = receipt(self.host, self.fetch)
        self.assertTrue(current["site"]["icp"])
        legacy = extract_site(
            self.host, self.docs[""], {}, current["site"]["capturedAt"], legacy_filing=True
        )
        self.assertFalse(legacy["icp"])
        self.docs[""] = self.html.replace(
            b"</body>", "<script>陇ICP备2023002645号</script></body>".encode()
        )
        hidden = receipt(self.host, self.fetch)
        self.assertFalse(hidden["site"]["icp"])
        old_flag = dict(current["site"], icp=False)
        self.assertEqual(current["prediction"], forecast(self.host, old_flag))

    def test_declined_paths_and_missing_map(self):
        self.docs["robots.txt"] = b"User-agent: *\nDisallow: /sitemap"
        record = receipt(self.host, self.fetch)
        self.assertEqual(self.calls, ["robots.txt", ""])
        self.assertIsNone(record["site"]["map"])
        self.assertEqual(record["prediction"]["caution"], "no-map")
        for rule in (
            b"User-agent: *\nDisallow: /",
            b"<html>error",
            b"User-agent: *\nCrawl-delay: 60",
        ):
            self.calls.clear()
            self.docs["robots.txt"] = rule
            with self.assertRaises(ValueError):
                collect(self.host, self.fetch)
            self.assertEqual(self.calls, ["robots.txt"])

    def test_no_silent_external_child_or_partial_map(self):
        self.docs["robots.txt"] = None
        self.docs["sitemap.xml"] = (
            b"<sitemapindex><sitemap><loc>https://example.net/sitemap.xml</loc></sitemap></sitemapindex>"
        )
        record = receipt(self.host, self.fetch)
        self.assertIsNone(record["site"]["map"])
        self.assertEqual(self.calls, ["robots.txt", "", "sitemap.xml"])

    def test_empty_content_is_an_abstention(self):
        self.docs.update(
            {"": b"<body>Welcome</body>", "sitemap.xml": None, "sitemap-index.xml": None}
        )
        result = receipt(self.host, self.fetch)
        self.assertIsNone(result["prediction"])
        self.assertEqual(result["reason"], "insufficient-structure")
        self.assertEqual(
            result["site"], extract_site(self.host, self.docs[""], {}, result["site"]["capturedAt"])
        )
        with self.assertRaises(ValueError):
            lookup(self.host, self.fetch)

    def test_each_document_requests_its_own_media_type_only_once(self):
        with patch("traffic_watch.cold_start.fetch_public", return_value=b"home") as fetch:
            for path, kind in [
                ("", "text/html"),
                ("robots.txt", "text/plain"),
                ("sitemap.xml", "application/xml"),
            ]:
                self.assertEqual(fetch_document(self.root + path), b"home")
                self.assertTrue(fetch.call_args.args[1]["Accept"].startswith(kind))
            self.assertEqual(fetch.call_count, 3)

    def test_invalid_input_makes_no_request(self):
        for name in (
            "https://127.0.0.1/",
            "http://example.org",
            "https://example.org:80",
            "https://blog.example.org/stats",
            "https://a.org?x=123",
            "a.local",
        ):
            with self.assertRaises(ValueError):
                receipt(name, self.fetch)
        self.assertFalse(self.calls)
