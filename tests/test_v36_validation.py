"""Boundary cases for recorded signals, fixed forecasts and provider permission."""

import json
import unittest
from hashlib import sha256
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from traffic_watch import public_firefly
from traffic_watch.cn_months import period, reported_days, verify_raw
from traffic_watch.io import json_bytes
from traffic_watch.public_information import counter_reader
from traffic_watch.public_month import dashboard, discover, measure
from traffic_watch.recorded_prior import compare, scale
from traffic_watch.sitemap_month import lookup
from traffic_watch.v36_validation import RESULTS, calendar, inputs, observation, study


class RecordedPriorTests(unittest.TestCase):
    def test_calendar_has_two_boundaries_and_does_not_invent_zeroes(self):
        good = {3: 16, 5: 6, 7: 1, 23: 11, 28: 1}
        out = scale(*inputs(good))
        self.assertEqual(out["recordedProjection"], 34)
        self.assertEqual((out["reportedDays"], out["positiveDays"]), (5, 5))
        with_zero = scale(*inputs({**good, 27: 0}))
        self.assertEqual((with_zero["reportedDays"], with_zero["positiveDays"]), (6, 5))
        for days in ({1: 2, 31: 1}, {8: 2, 9: 2, 31: 8}, {7: 3, 19: 1, 25: 4}, {1: 8, 3: 8, 24: 2}):
            self.assertIsNone(scale(*inputs(days)))
        self.assertEqual(scale(*inputs({7: 1, 14: 1, 28: 1}))["recordedProjection"], 3)

    def test_reject_inconsistent_and_duplicate_reports(self):
        stats, daily = inputs({1: 10, 12: 12, 31: 1})
        with self.assertRaises(ValueError):
            scale({"pageviews": 22}, daily)
        daily["pageviews"].append(daily["pageviews"][0])
        with self.assertRaises(ValueError):
            scale(stats, daily)
        for total, dates in [
            (0, {"31": 0}),
            (1, {"00": 1}),
            (1, {"1": True}),
            (0, {"2": -1}),
            (9, {"2": 1}),
            (True, {"1": 1}),
        ]:
            with self.assertRaises(ValueError):
                calendar(total, dates, 30)

    def test_empty_reports_and_incomplete_days_are_separate(self):
        def sample(data):
            return observation(
                {
                    "source": "https://cloud.umami.is/share/testrecord",
                    "region": "/analytics/eu",
                    "evidence": {"stats": "a" * 64, "daily": "b" * 64},
                    "reported": data,
                    "total": sum(data.values()),
                }
            )

        self.assertEqual(sample({})["status"], "empty")
        self.assertNotIn("actual", sample({"1": 0}))
        self.assertEqual(sample({"1": 2, "30": 1})["status"], "gapped")
        self.assertTrue(sample({"1": 2, "30": 1})["bothWeeks"])
        self.assertFalse(sample({"1": 2, "23": 1})["bothWeeks"])
        self.assertEqual(sample({str(d): 1 for d in range(1, 31)})["status"], "complete")
        with self.assertRaises(ValueError):
            observation({"reason": "blocked", "total": 1})

    def test_diagnostic_never_replaces_a_supported_weekday_forecast(self):
        calendar_info = {"reportedDays": 24, "recordedProjection": 97}
        row = compare(455, "partial-weekday", 147, calendar_info)
        self.assertEqual((row["released"], row["withSparsePrior"]), (147, 147))
        self.assertEqual(row["withBlend"], 259)
        row = compare(None, "insufficient", None, calendar_info)
        self.assertIsNone(row["released"])
        self.assertEqual(row["withSparsePrior"], 97)

    def test_public_cli_distinguishes_site_and_counter(self):
        host = "tiny.example"
        tag = b'<script src="https://metrics.example.org/script.js" data-website-id="public"></script>'
        panel = (
            b'<a href="https://metrics.example.org/share/OpenReport?date=30day&amp;page=1">Open</a>'
        )
        extra = b'<a href="/archives/">Archive</a><a href="/story">Story</a>'
        calls = []

        def read(url, headers=None):
            u = urlsplit(url)
            calls.append(u.path)
            if u.netloc == host:
                if u.path == "/":
                    return tag + panel + content
                raise HTTPError(url, 404, "missing", None, None)
            if u.path == "/api/share/OpenReport":
                self.assertFalse(u.query)
                return json.dumps(dict(domain=host, websiteId="public", token="mock-context"))
            params = parse_qs(u.query)
            self.assertEqual(params["hostname"], [host])
            self.assertEqual(
                params["endAt"], [str(int(period("2026-11")[0].timestamp()) * 1000 - 1)]
            )
            self.assertNotIn("date", params)
            self.assertNotIn("page", params)
            stats, daily = inputs({3: 16, 5: 6, 7: 1, 23: 11, 28: 1})
            return json.dumps(stats if u.path.endswith("/stats") else daily)

        for content in (b"", extra):
            calls.clear()
            _, result = lookup(host, read, forecast_only=True)
            if content:
                self.assertIn("estimate", result)
                self.assertEqual(result["model"], "home-structure")
            scenario = result["recordedCounter"] if content else result
            self.assertEqual(scenario["recordedProjection"], 34)
            self.assertEqual(scenario["model"], "recorded-only")
            for key in ("estimate", "pageviews", "low", "high"):
                self.assertNotIn(key, scenario)
            self.assertNotIn("mock-context", json.dumps(result))
            self.assertEqual(sum(path.endswith("/pageviews") for path in calls), 1)

    def test_published_replay_includes_missing_outcomes(self):
        report = study()
        self.assertEqual(RESULTS.read_bytes(), json_bytes(report))
        self.assertEqual(report["screened"]["attempts"], 34)
        self.assertEqual(report["primary"]["recorded"], 19)
        compare = report["primary"]["scores"]
        self.assertEqual((compare["sitePoint"]["count"], compare["replay"]["count"]), (16, 17))
        self.assertEqual(compare["released"]["hits"], 1)
        self.assertEqual(compare["sitePoint"]["hits"], 4)
        self.assertEqual(compare["replay"]["hits"], 5)
        self.assertEqual(compare["weeklyReplay"]["hits"], 8)
        records = {row["host"]: row for row in report["rows"]}
        self.assertIsNone(records["angforever.top"]["sitePoint"])
        self.assertEqual(records["angforever.top"]["replay"], 62)
        self.assertEqual(records["blog.qwqsky.top"]["sitePoint"], 123)
        self.assertEqual(len(report["controls"]), 24)
        self.assertEqual(sum(report["screened"]["status"].values()), 34)
        self.assertNotIn("actual", report["controls"]["blog.xomoe.cn"])
        self.assertEqual(report["controls"]["blog.wei.qzz.io"]["actual"], 13)
        self.assertEqual(report["controls"]["blog.furry.ist"]["released"], 147)


class PublicLinksTests(unittest.TestCase):
    def test_display_settings_and_filters(self):
        tag = '<script src="https://metrics.example.org/script.js" data-website-id="a"></script>'

        def page(query, rel=""):
            return (
                tag
                + f'<a rel="{rel}" href="https://metrics.example.org/share/visible?{query}">Source</a>'
            ).encode()

        for query in ("date=30day&amp;page=1", "date=12month", "theme=dark&amp;page=1"):
            self.assertEqual(
                dashboard(page(query))[-1], "https://metrics.example.org/share/visible"
            )
        for query in (
            "date=30day&amp;date=30day",
            "date=30day&amp;path=test",
            "date=30day%26page%3D1",
            "hostname=example.org",
            "page=1#bad",
            "theme=1",
            "date=7day",
            "page=2",
        ):
            self.assertIsNone(dashboard(page(query)))
        for rel in ("nofollow", "noreferrer ugc", "sponsored"):
            self.assertIsNone(discover("example.org", page("date=30day", rel), self.fail))
        self.assertIsNone(
            dashboard(page("date=30day") + page("date=30day").replace(b"visible", b"other"))
        )

    def test_provider_exclusion_stops_requests_before_credentials(self):
        for policy in (
            b"User-agent: *\nDisallow: /",
            b"User-agent: TrafficWatch\nDisallow: /analytics",
            b"<html>blocked",
        ):
            calls = []

            def fetch(url, headers=None, *, calls=calls, policy=policy):
                calls.append((url, headers))
                return policy

            read = counter_reader(fetch)
            for path in ("share/visible", "websites/abc/pageviews"):
                with self.assertRaises(ValueError):
                    read("https://cloud.umami.is/analytics/us/api/" + path, {"header": "sensitive"})
            self.assertEqual(calls, [("https://cloud.umami.is/robots.txt", None)])

    def test_robots_cache_is_scoped_to_a_single_lookup(self):
        calls = []

        def fetch(url, headers=None):
            calls.append(url)
            if url.endswith("robots.txt"):
                raise HTTPError(url, 404, "absent", None, None)
            return b"{}"

        for _ in range(2):
            read = counter_reader(fetch)
            for _ in range(2):
                self.assertEqual(read("https://metrics.example.org/api/share/visible"), b"{}")
        self.assertEqual(calls.count("https://metrics.example.org/robots.txt"), 2)
        self.assertEqual(calls.count("https://metrics.example.org/api/share/visible"), 4)


class LoaderTests(unittest.TestCase):
    """Use small synthetic scripts and temporarily pin *only* their test digests."""

    host = "tiny.example"
    site = "fe672001-2882-49bf-a2cd-cb9331a01d76"
    base = "https://cloud.umami.is/analytics/us"
    source = base + "/share/SiteStats"
    expected = ("cloud.umami.is", "SiteStats", site, source)

    def test_only_a_matching_dashboard_and_explicit_link_are_used(self):
        code = f"""<script>(function(){{const websiteId = "{self.site}";
const scriptUrl = "https://cloud.umami.is/script.js";
const hostUrl = "";
const replaysScriptUrl = "";
const collectWebVitals = false;
const replaysEnabled = false;
const replaysSampleRate = 0;
const replaysMaskLevel = "strict";
const replaysMaxDuration = 300;
const replaysBlockSelector = "";
const localPreview = false;
fireflyAnalyticsSrc</script>"""
        home = code + '<a href="/analytics/">Stats</a>'
        page = (
            code
            + f'<div data-umami-dashboard data-ready="true" data-api-base="{self.base}" '
            + f'data-share-id="SiteStats"><a href="{self.source}">Counter</a></div>'
        )
        calls = []

        def fetch(url):
            calls.append(url)
            if url == "https://tiny.example/robots.txt":
                return b"User-agent: *\nAllow: /"
            self.assertEqual(url, "https://tiny.example/analytics/")
            return linked.encode()

        self.assertIsNone(discover(self.host, home.encode(), self.fail))
        with patch.object(public_firefly, "_LOADER", sha256(b"fireflyAnalyticsSrc").hexdigest()):
            linked = page
            self.assertEqual(discover(self.host, home.encode(), fetch), self.expected)
            self.assertEqual(len(calls), 2)
            for bad in (
                home.replace("analytics/", "statistics/"),
                home.replace("fireflyAnalyticsSrc", "fireflyAnalyticsSrcExtra"),
                home.replace("cloud.umami.is", "unrelated.example"),
                home.replace("<a ", '<a rel="nofollow" '),
                home.replace("<a ", "<a hidden "),
                home + '<script data-website-id="another"></script>',
                home + '<a href="/analytics">Other</a>',
                "<meta name='robots' content='none'>" + home,
                '<base href="https://other.example/">' + home,
            ):
                self.assertIsNone(discover(self.host, bad.encode(), self.fail))
            for invalid in (
                page.replace("data-umami-dashboard", "hidden data-umami-dashboard"),
                page.replace('data-ready="true"', 'data-ready="false"'),
                page.replace("/us/share", "/eu/share"),
                page.replace('data-share-id="SiteStats"', 'data-share-id="OtherSite"'),
                page.replace(self.site, "0" * 8 + self.site[8:]),
                page.replace("<a ", '<a rel="sponsored" '),
                page.replace("href=", "data-url="),
                page + '<a href="https://other.example/share/Public">Other</a>',
                page + page,
            ):
                linked = invalid
                self.assertIsNone(discover(self.host, home.encode(), fetch))
            blocked = b"User-agent: *\nDisallow: /analytics"
            self.assertIsNone(discover(self.host, home.encode(), lambda url: blocked))

    def test_deferred_widget_requires_reviewed_code_and_visible_hyperlink(self):
        loader = f'umami-analytics-script.setAttribute("data-website-id", "{self.site}")'
        widget = f'umami({{shareUrl:"{self.source}"}})'
        anchor = '<a id="umami-link">Public</a>'
        page = anchor + f'<script>{loader}</script><script type="module">{widget}</script>'
        self.assertIsNone(discover(self.host, page.encode(), self.fail))
        with patch.multiple(
            public_firefly,
            _DEFERRED=sha256(loader.replace(self.site, "<website-id>").encode()).hexdigest(),
            _WIDGET=sha256(widget.replace(self.source, "<share-url>").encode()).hexdigest(),
        ):
            self.assertEqual(discover(self.host, page.encode(), self.fail), self.expected)
            for bad in (
                page.replace(loader, loader + "more"),
                page.replace(widget, widget + "more"),
                page.replace("<a ", "<span "),
                page.replace("<a ", "<a hidden "),
                page.replace("<a ", '<a rel="ugc" '),
                page.replace(self.source, self.source + "?path=news"),
                page.replace("cloud.umami.is", "other.example"),
                page.replace("<script>", '<script type="text/plain">'),
                page + anchor,
                page + '<a href="https://other.example/share/Public">Other</a>',
                page + f"<script>{loader}</script>",
            ):
                self.assertIsNone(discover(self.host, bad.encode(), self.fail))


class CounterMonthTests(unittest.TestCase):
    def test_strict_calendar_rejects_unexpected_timestamps_and_false_counts(self):
        days = [{"x": f"2026-11-{n:02}", "y": 3} for n in range(1, 31)]
        for date in ("2026-11-01junk", "2026-11-01T11:00:00Z", "2026-11-31", "2026-11-00", None):
            bad = [{"x": date, "y": 3}, *days[1:]]
            with self.assertRaises(ValueError):
                verify_raw("2026-11", {"pageviews": 90}, {"pageviews": bad})
        for value in (True, 1.0, -1, "1"):
            with self.assertRaises(ValueError):
                reported_days(
                    "2026-11", {"pageviews": 1}, {"pageviews": [{"x": "2026-11-01", "y": value}]}
                )

    def test_observed_total_is_never_used_as_a_forecast_or_full_site_value(self):
        host = "tiny.example"
        home = (
            b'<script src="https://metrics.example.org/script.js" data-website-id="public"></script>'
            b'<a href="https://metrics.example.org/share/OpenReport">Stats</a>'
        )
        november = int(period("2026-11")[0].timestamp()) * 1000
        requests = []

        def read(url, headers=None):
            u = urlsplit(url)
            if u.netloc == host:
                if u.path == "/":
                    return home
                raise HTTPError(url, 404, "missing", None, None)
            if u.path.endswith("/share/OpenReport"):
                return json.dumps(dict(domain=host, websiteId="public", token="mock-context"))
            current = int(parse_qs(u.query)["startAt"][0]) == november
            requests.append(current)
            if current:
                if u.path.endswith("/stats"):
                    return json.dumps({"pageviews": total})
                return json.dumps(
                    {"pageviews": [{"x": "2026-11-01", "y": 15}, {"x": "2026-11-08", "y": 0}]}
                )
            stats, daily = inputs(previous)
            return json.dumps(stats if u.path.endswith("/stats") else daily)

        total = 15
        previous = {i: 10 for i in range(1, 32)}
        with self.assertRaises(ValueError):
            measure(host, home, read)
        label, regular = lookup(host, read)
        self.assertIn("缺失", label)
        info = regular["incompleteMonth"]
        self.assertEqual(regular["estimate"], 300)
        self.assertEqual(info["model"], "reported-only")
        self.assertEqual(
            (
                info["recordedPageviews"],
                info["reportedDays"],
                info["positiveDays"],
                info["missingDays"],
            ),
            (15, 2, 1, 28),
        )
        for key in ("pageviews", "estimate", "low", "high"):
            self.assertNotIn(key, info)
        requests.clear()
        _, cold = lookup(host, read, forecast_only=True)
        self.assertEqual(requests, [False, False])
        self.assertEqual(cold, {k: v for k, v in regular.items() if k != "incompleteMonth"})
        previous = {}
        _, standalone = lookup(host, read)
        self.assertEqual(standalone, info)
        total = 200
        previous = {i: 10 for i in range(1, 32)}
        _, conflict = lookup(host, read)
        self.assertEqual(cold, conflict)
        self.assertNotIn("mock-context", json.dumps(regular))


class DirectoryTests(unittest.TestCase):
    script = '<script data-website-id="public" src="https://cloud.umami.is/script.js"></script>'

    def test_directory_needs_one_site_link_and_its_verified_card(self):
        first = "https://cloud.umami.is/share/PublicSite"
        other = "https://cloud.umami.is/share/OtherSite"
        outer = f'<a href="{first}">Report</a>'
        card = f'<section data-umami-site="PublicSite">{outer}</section>'
        second = card.replace("PublicSite", "OtherSite")
        page = self.script + outer + card + second
        calls = []

        def fetch(url):
            calls.append(url)
            return current.encode()

        host = "small.example"
        current = page
        for href in (
            "/site/census/",
            "./traffic/",
            "stats",
            "https://small.example/site/analytics",
        ):
            home = (self.script + f'<a href="{href}">Report</a>').encode()
            result = discover(host, home, fetch)
            self.assertEqual(result, ("cloud.umami.is", "PublicSite", "public", first))
        self.assertEqual(calls[0], "https://small.example/site/census/")
        self.assertEqual(len(calls), 4)
        for bad in (
            page.replace("public", "other"),
            page.replace(self.script, ""),
            page.replace('data-umami-site="PublicSite"', 'data-umami-site="OtherSite"'),
            page.replace(outer, "", 1),
            page + outer.replace(first, other),
            page + '<a href="https://other.example/share/Something">More</a>',
            page.replace(card, card.replace("<section", "<section hidden")),
            page.replace("href=", 'rel="nofollow" href='),
        ):
            current = bad
            self.assertIsNone(discover(host, home, fetch))
        for href in (
            "../site/census",
            "https://other.example/site/census/",
            "/site/census/?page=1",
            "/.//site/census/",
            "/posts/site/census",
            ".//site/census/",
        ):
            home = (self.script + f'<a href="{href}">Report</a>').encode()
            self.assertIsNone(discover(host, home, self.fail))

    def test_disallowed_census_fetch_does_not_reach_a_dashboard(self):
        def read(url, headers=None):
            self.assertEqual(url, "https://small.example/robots.txt")
            return b"User-agent: *\nDisallow: /site/"

        home = (self.script + '<a href="/site/census/">Stats</a>').encode()
        with self.assertRaises(ValueError):
            discover("small.example", home, counter_reader(read))
