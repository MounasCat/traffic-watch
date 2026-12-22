"""Public dashboards and static-host fallbacks used by the URL-only CLI."""

import json
import unittest
from urllib.parse import parse_qs, urlsplit

from traffic_watch.public_month import dashboard, measure
from traffic_watch.sitemap_month import probe


class DiscoveryTest(unittest.TestCase):
    cloud = (
        b'<script data-website-id="public" src="https://analytics.umami.is/script.js"></script>'
        b'<a href="https://cloud.umami.is/analytics/eu/share/panel">Analytics</a>'
    )

    def test_explicit_cloud_region_stays_on_the_dashboard_origin(self):
        def fetch(url, headers=None):
            u = urlsplit(url)
            self.assertEqual((u.scheme, u.netloc), ("https", "cloud.umami.is"))
            self.assertTrue(u.path.startswith("/analytics/eu/api/"))
            route = u.path.removeprefix("/analytics/eu/api/")
            if route == "share/panel":
                self.assertIsNone(headers)
                return json.dumps({"websiteId": "public", "token": "ephemeral"})
            self.assertEqual(headers["x-umami-share-token"], "ephemeral")
            if route == "websites/public":
                return json.dumps({"domain": "example.org"})
            self.assertEqual(parse_qs(u.query)["hostname"], ["example.org"])
            if route == "websites/public/stats":
                return json.dumps({"pageviews": {"value": 30}})
            self.assertEqual(route, "websites/public/pageviews")
            days = [{"x": f"2026-11-{day:02}", "y": 1} for day in range(1, 31)]
            return json.dumps({"pageviews": days})

        themed = self.cloud.replace(b"/analytics/eu/share/panel", b"/share/panel?theme=dark")
        self.assertEqual(dashboard(themed)[:3], ("cloud.umami.is", "panel", "public"))
        self.assertIsNone(dashboard(themed.replace(b"theme=dark", b"theme=dark&path=post")))
        result = measure("example.org", self.cloud, fetch)
        self.assertEqual(result["pageviews"], 30)
        self.assertNotIn("ephemeral", json.dumps(result))
        self.assertIsNone(measure("www.example.org", self.cloud, fetch))
        self.assertIsNone(dashboard(self.cloud.replace(b"analytics/eu/", b"analytics/new/")))
        for fake in (
            self.cloud.replace(b"analytics.umami.is", b"cdn.umami.is"),
            self.cloud.replace(b"cloud.umami.is", b"cloud.umami.is.test"),
            self.cloud.replace(b"/script.js", b"/script.js?alias"),
            self.cloud.replace(b"umami.is", b"example.net"),
        ):
            self.assertIsNone(measure("example.org", fake, self.fail))

    def test_static_host_html_and_malformed_maps_are_different(self):
        first = "https://example.org/sitemap.xml"
        second = "https://example.org/sitemap-index.xml"
        raw = b"<urlset><url><loc>https://example.org/post</loc></url></urlset>"
        docs = {first: b"\n<!DOCTYPE html><html><body></body></html>", second: raw}
        result = probe("example.org", b"<p>ok</p>", docs.pop)
        self.assertEqual(result["pages"], 1)
        self.assertEqual(result["documents"][0]["url"], second)
        self.assertFalse(docs)
        wrong = raw.replace(b"example.org", b"example.net")
        with self.assertRaisesRegex(ValueError, "Unexpected sitemap origin"):
            probe("example.org", b"<p>ok</p>", {first: wrong}.pop)
