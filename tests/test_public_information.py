"""Bounded same-origin discovery, calendar isolation and map reuse."""

import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from traffic_watch.cn_months import period
from traffic_watch.public_information import allowed, candidate, mapped_links
from traffic_watch.public_month import discover
from traffic_watch.sitemap_month import lookup, read_maps

HOST = "example.org"
ROOT = f"https://{HOST}/"
HOME = (
    b'<script src="https://cloud.umami.is/script.js" data-website-id="site"></script>'
    b'<a href="/posts/one">Article</a>'
)
URI = "https://cloud.umami.is/analytics/us/share/news"
PANEL = f'<a href="{URI}?date=30day&amp;page=1&amp;theme=light">Dashboard</a>'.encode()
INFO = ROOT + "zh/traffic"
MAP = (
    f"<urlset><url><loc>{INFO}</loc></url><url><loc>{ROOT}en/traffic</loc></url>"
    f"<url><loc>{ROOT}zh/uses</loc></url><url><loc>{ROOT}posts/one</loc></url></urlset>"
).encode()


class PublicInformationTest(unittest.TestCase):
    def test_query_rule_needs_a_literal_question_mark(self):
        rule = b"User-agent: *\nDisallow: /*?*  # parameters\n"
        for suffix in ("", "sitemap.xml", "zh/stats/", "foo/index-2.xml"):
            with self.subTest(suffix=suffix):
                self.assertTrue(allowed(HOST, ROOT + suffix, lambda _: rule))

        for suffix in (
            "?",
            "?p=1",
            "sitemap.xml?after=1",
            "%3F",
            "x%253fa",
            "x#section",
            "a/../x",
            "./x",
            "/x",
            "a//x",
            "x\r",
            "\\\\x",
        ):
            with self.subTest(suffix=suffix):
                self.assertFalse(allowed(HOST, ROOT + suffix, lambda _: rule))
        for address in (
            "https://other.example/",
            "https://other.example",
            ROOT[:-1] + "?q=1",
            "?q=1",
        ):
            with self.subTest(address=address):
                self.assertFalse(allowed(HOST, address, lambda _: rule))

    def test_query_rule_does_not_override_other_exclusions(self):
        rule = b"User-agent: *\nAllow: /\nDisallow: /*?*\n"
        for block in (
            b"Disallow: /",
            b"Disallow: /*",
            b"Disallow: /*stats",
            b"Disallow: /%73tats",
            b"User-agent: TrafficWatch\nDisallow: /stats",
            b"User-agent: Bot\nAllow: /\nUser-agent: *\nDisallow: /stats",
            b"Content-Signal: search=no",
            b"Content-Signal: ai-input=no",
            b"Crawl-delay: 1",
            b"Request-rate: 1/10",
        ):
            with self.subTest(block=block):
                self.assertFalse(allowed(HOST, ROOT + "stats", lambda _, data=rule + block: data))

    def test_only_an_explicit_same_host_location_is_eligible(self):
        urls = [
            ROOT + path
            for path in ("about", "zh/traffic?q=1", "stats#section", "a/../stats", "%73tats")
        ]
        urls += [
            "https://elsewhere.example/stats",
            "https://example.org:443/stats",
            "http://example.org/analytics/",
            "https://example.org@evil.example/traffic",
            "//example.org/stats",
        ]
        urls.extend(
            ROOT + path
            for path in ("tag/analytics/", "categories/tools/", "en/tags/tools/", "posts/uses")
        )
        self.assertIsNone(candidate(HOST, urls))
        tools = ROOT + "blog/zh/read-write-tools"
        self.assertEqual(candidate(HOST, [tools]), tools)
        self.assertEqual(candidate(HOST, [tools, ROOT + "en/traffic", INFO]), INFO)
        seen = set()
        with self.assertRaises(ValueError):
            read_maps(HOST, "unused", lambda _: MAP.replace(b"en/", b"en/?"), locations=seen)
        self.assertFalse(seen)

    def test_opt_out_and_ambiguous_tracker_prevent_expansion(self):
        for html in (
            b"<p>No tracker</p>",
            b'<base href="/">' + HOME,
            b'<meta name="robots" content="noindex, nofollow">' + HOME,
            b'<meta name="TrafficWatch" content="none">' + HOME,
            HOME + HOME.replace(b'="site"', b'="other"'),
            HOME + b'<a href="https://example.com/share/other">Other</a>',
        ):
            self.assertIsNone(discover(HOST, html, self.fail, sitemap_links=self.fail))
        raw = HOME + b'<a href="/about/">About</a>'
        self.assertIsNone(discover(HOST, raw, lambda _: b"<p>None</p>", sitemap_links=self.fail))

    def test_one_page_only_when_robots_and_publisher_allow(self):
        for blocked in (
            b"User-agent: *\nDisallow: /zh/",
            b"User-agent: *\nAllow: /\nUser-agent: Bot\nAllow: /\nUser-agent: *\nDisallow: /zh/",
            b"User-agent: *\nContent-Signal: search=no",
            b"User-agent: *\nDisallow: /%7Ah/",
            b"User-agent: TrafficWatch\nDisallow: /",
            b"User-agent: *\nDisallow: /*traffic",
            b"User-agent: *\nCrawl-delay: 10",
            b"<!DOCTYPE html>",
            301,
            403,
            429,
            500,
        ):

            def denied(url, content=blocked):
                self.assertEqual(url, ROOT + "robots.txt")
                if isinstance(content, int):
                    raise HTTPError(url, content, "denied", {}, None)
                return content

            self.assertFalse(list(mapped_links(HOST, [INFO], denied)))

        def page(url, raw=PANEL):
            if url == ROOT + "robots.txt":
                raise HTTPError(url, 404, "no robots", {}, None)
            self.assertEqual(url, INFO)
            return raw

        self.assertEqual(list(mapped_links(HOST, [INFO], page)), [URI])
        for bad in (
            b'<base href="/">' + PANEL,
            b'<meta name="robots" content="none">' + PANEL,
            PANEL.replace(b"<a ", b'<a rel="ugc" '),
            PANEL.replace(b"page=1", b"theme=dark"),
            PANEL.replace(b"date=30day", b"path=one"),
            PANEL.replace(b"date=30day", b"date=30day&amp;hostname=evil"),
            PANEL.replace(b"date=30day", b"date=30day%26page%3D1"),
        ):
            self.assertFalse(list(mapped_links(HOST, [INFO], lambda u, raw=bad: page(u, raw))))

    def test_forecast_queries_only_the_previous_calendar_month(self):
        calls = []
        api = "https://cloud.umami.is/analytics/us/api/"

        def fetch(url, headers=None):
            calls.append(url)
            if url.startswith(api + "websites/site/"):
                parsed = urlsplit(url)
                query = parse_qs(parsed.query)
                self.assertEqual(query["hostname"], [HOST])
                self.assertEqual(
                    int(query["startAt"][0]), int(period("2026-10")[0].timestamp() * 1000)
                )
                self.assertEqual(
                    int(query["endAt"][0]), int(period("2026-11")[0].timestamp() * 1000) - 1
                )
                self.assertFalse({"date", "page", "theme"} & query.keys())
                self.assertEqual(headers["x-umami-share-token"], "temporary")
                if parsed.path.endswith("/stats"):
                    return b'{"pageviews":310}'
                self.assertEqual(query["timezone"], ["Asia/Shanghai"])
                return json.dumps(
                    {"pageviews": [{"x": f"2026-10-{d:02}", "y": 10} for d in range(1, 32)]}
                )
            self.assertIsNone(headers)
            return {
                ROOT: HOME,
                ROOT + "sitemap.xml": MAP,
                ROOT + "robots.txt": b"User-agent: *\nAllow: /",
                INFO: PANEL,
                api
                + "share/news": b'{"websiteId":"site","domain":"example.org","token":"temporary"}',
            }[url]

        _, result = lookup(HOST, fetch, forecast_only=True)
        self.assertEqual(result["source"], URI)
        self.assertEqual(result["priorPv"], 310)
        self.assertEqual(result["model"], "prior-weekday")
        self.assertEqual(result["weekCheck"]["weeklyScenarios"], [300] * 4)
        self.assertEqual(result["weekCheck"]["compatibleEstimate"], result["estimate"])
        self.assertEqual(calls[:4], [ROOT, ROOT + "sitemap.xml", ROOT + "robots.txt", INFO])
        self.assertEqual(len(calls), 7)
        self.assertNotIn("temporary", json.dumps(result))

    def test_unavailable_page_does_not_refetch_map(self):
        calls = []

        def fetch(url):
            calls.append(url)
            return {
                ROOT: HOME,
                ROOT + "sitemap.xml": MAP,
                ROOT + "robots.txt": b"User-agent: *\nDisallow: /",
            }[url]

        with patch("traffic_watch.sitemap_month.load", return_value={"hosts": {}, "rows": {}}):
            _, result = lookup(HOST, fetch, forecast_only=True)
        self.assertEqual(calls, [ROOT, ROOT + "sitemap.xml", ROOT + "robots.txt"])
        self.assertEqual(result["model"], "home-structure")
