"""Public dashboards and static-host fallbacks used by the URL-only CLI."""

import json
import unittest
from urllib.parse import parse_qs, urlsplit

from traffic_watch.public_month import dashboard, discover, linked_pages, measure
from traffic_watch.sitemap_month import lookup, probe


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

    def test_match_public_widget_literals_and_require_one_tracker(self):
        tag = self.cloud.split(b"<a")[0]
        url = b"https://cloud.umami.is/analytics/us/share/Open"
        runtime = b'<script type="module">const umami={shareUrl:"' + url + b'"}</script>'
        json_widget = b'<script>initUmami({"shareUrl":"' + url + b'"})</script>'
        for block in (runtime, json_widget):
            pair = dashboard(tag + block, "blog.example")
            self.assertEqual(pair, ("cloud.umami.is", "Open", "public", url.decode()))
            for bad in [
                block.replace(b"cloud.umami.is", b"stats.invalid"),
                block.replace(b"shareUrl", b"shareToken"),
                block.replace(b"/Open", b"/Open?query=private"),
                block.replace(b"/Open", b"/Open/../../../secret"),
                block.replace(b"Open", b'Open" + code + "'),
                b"<template>" + block + b"</template>",
                block + block.replace(b"/us/", b"/eu/"),
                block + block.replace(b"/Open", b"/Other"),
            ]:
                self.assertIsNone(dashboard(tag + bad, "blog.example"))
            self.assertIsNone(dashboard(tag + tag.replace(b"public", b"other") + block))
        self.assertIsNone(dashboard(tag + runtime.replace(b"module", b"text/plain")))
        self.assertIsNone(dashboard(tag + runtime.replace(b"umami", b"other")))
        legacy = b'<a href="' + url + b'/Blog?theme=dark">Statistics</a>'
        self.assertEqual(
            dashboard(tag + runtime + legacy)[:3], ("cloud.umami.is", "Open", "public")
        )

    def test_follow_at_most_one_explicit_information_link(self):
        tag, link = self.cloud.split(b"<a", 1)
        page = b"<a" + link
        calls = []

        def fetch(url):
            calls.append(url)
            return page

        raw = tag + b'<a href="/about/">Owner</a><a href="/stats">Stats</a>'
        self.assertEqual(discover("example.org", raw, fetch), dashboard(self.cloud))
        self.assertEqual(calls, ["https://example.org/about/"])
        for href in (
            "https://other.example/about/",
            "//example.org/about/",
            "/posts/about/",
            "http://example.org/about/",
            "/about?key=1",
            "/about#name",
            "/About/%20",
            "https://example.org:443/stats",
            "https://example.org@other.example/about",
        ):
            self.assertEqual(linked_pages(f'<a href="{href}">Info</a>'.encode(), "example.org"), [])
        for bad in (
            b'<a rel="nofollow" href="/about/">Info</a>',
            b'<meta name="robots" content="none"><a href="/about/">Info</a>',
            b'<base href="https://other.example/"><a href="/about/">Info</a>',
            b'<template><a href="/about/">Info</a></template>',
        ):
            self.assertIsNone(discover("example.org", tag + bad, self.fail))
        self.assertIsNone(discover("example.org", raw, lambda _: raw))
        self.assertIsNone(discover("example.org", raw.replace(tag, b""), self.fail))
        self.assertIsNone(
            discover("example.org", tag.replace(b"script.js", b"recorder.js") + page, self.fail)
        )
        conflicting = raw + page + page.replace(b"/panel", b"/other")
        self.assertIsNone(discover("example.org", conflicting, self.fail))

    def test_replay_uses_only_october_even_when_november_is_in_the_archive(self):
        host = "lm520.cc"
        requested = []

        def fetch(url, headers=None):
            requested.append(url)
            if url == "https://" + host + "/":
                return self.cloud
            path = urlsplit(url)
            self.assertEqual(path.netloc, "cloud.umami.is")
            if path.path.endswith("share/panel"):
                self.assertIsNone(headers)
                return json.dumps({"websiteId": "public", "domain": host, "token": "one-time"})
            self.assertEqual(headers["x-umami-share-token"], "one-time")
            params = parse_qs(path.query)
            self.assertEqual(params["hostname"], [host])
            from traffic_watch.cn_months import period

            self.assertEqual(
                int(params["startAt"][0]), int(period("2026-10")[0].timestamp()) * 1000
            )
            self.assertEqual(
                int(params["endAt"][0]), int(period("2026-11")[0].timestamp()) * 1000 - 1
            )
            if path.path.endswith("/stats"):
                return json.dumps({"pageviews": 310})
            self.assertTrue(path.path.endswith("/pageviews"))
            return json.dumps(
                {"pageviews": [{"x": f"2026-10-{i:02}", "y": 10} for i in range(1, 32)]}
            )

        label, forecast = lookup(host, fetch, forecast_only=True)
        self.assertIn("未查询", label)
        self.assertEqual(len(requested), 4)
        self.assertEqual((forecast["estimate"], forecast["priorPv"]), (300, 310))
        self.assertNotIn("one-time", json.dumps(forecast))
        with self.assertRaises(ValueError):
            measure(host, self.cloud, self.fail, allow_previous=True, prior_only=True)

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

    def test_generic_cloud_share_with_an_empty_first_region(self):
        raw = self.cloud.replace(b"analytics/eu/", b"")
        seen = []

        def fetch(url, headers=None):
            target = urlsplit(url)
            region = target.path.split("/")[2]
            seen.append(region)
            if "/share/" in target.path:
                self.assertIsNone(headers)
                return json.dumps(
                    dict(websiteId="public", domain="example.org", token="temporary-" + region)
                )
            self.assertEqual(headers["x-umami-share-token"], "temporary-" + region)
            self.assertEqual(parse_qs(target.query)["startAt"], ["1790784000000"])
            if target.path.endswith("/stats"):
                return json.dumps(dict(pageviews=0 if region == "us" else 31))
            days = [{"x": f"2026-10-{i:02}", "y": 1} for i in range(1, 32)]
            return json.dumps(dict(pageviews=[] if region == "us" else days))

        self.assertEqual(measure("example.org", raw, fetch, prior_only=True)["estimate"], 30)
        self.assertEqual(seen, ["us"] * 3 + ["eu"] * 3)
        seen.clear()
        with self.assertRaises(ValueError):
            measure("example.org", self.cloud.replace(b"/eu/", b"/us/"), fetch, prior_only=True)
        self.assertEqual(seen, ["us"] * 3)
        seen.clear()

        def inconsistent(url, headers=None):
            result = fetch(url, headers)
            return json.dumps({"pageviews": 4}) if "/stats?" in url else result

        with self.assertRaises(ValueError):
            measure("example.org", raw, inconsistent, prior_only=True)
        self.assertEqual(seen, ["us"] * 3)
