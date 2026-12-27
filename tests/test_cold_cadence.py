"""Paired replay, conservative HTML selection and validation without a network."""

import unittest
from copy import deepcopy
from datetime import date
from math import log1p
from unittest.mock import patch

from traffic_watch import cold_cadence as cadence
from traffic_watch import cold_pairs, cold_start
from traffic_watch.signal_sources import load


class CadenceTest(unittest.TestCase):
    def test_one_domain_one_weight_and_ignore_disclosures(self):
        source = """
        <a href="https://a.example/">Home</a>
        <a href="http://a.example/?q=1">Again</a>
        <a href="https://b.example">Two</a>
        <a href="//b.example/story#tag">Post</a>
        <a href="./article">Self</a>
        <a href="https://miit.gov.cn/s/">备案</a>
        <a href="https://c.example/share/123">Dashboard</a>
        <a href="https://stats.example/news">Stats</a>
        <a href="https://d.example/count"><img alt="访问统计"></a>
        <template><a href="https://e.example">Hidden</a></template>
        <p aria-hidden="true"><a href="https://f.example">Ignored</a></p>
        <div class="visitor-stats"><a href="https://g.example/">Badge</a></div>
        """.encode()
        self.assertEqual(
            cadence.inspect_home(source, "home.example"), cadence.HomeContext(1, 1, 0.0)
        )

    def test_invalid_repeated_and_later_days(self):
        raw = """
        <time datetime="2026-11-30">2026年11月30日</time>
        <p>2026-10-31</p><p>2026-02-30</p><p>2026-12-01</p>
        <script>2026-10-29</script><template>2026-10-30</template>
        """.encode()
        self.assertEqual(cadence.inspect_home(raw, "home.example").recent_mass, 1.5)
        self.assertEqual(
            cadence.inspect_home(raw, "home.example", date(2026, 10, 31)).recent_mass, 1
        )
        base = [None, None, 1, 2, 3]
        context = cadence.HomeContext(1, 1, 1.5)
        self.assertEqual(
            cadence.adjust(False, base, context), [None, None, 1, log1p(1.5), 3 + log1p(1.5)]
        )
        self.assertEqual(cadence.adjust(True, base, context), base)
        self.assertEqual(base, [None, None, 1, 2, 3])

    def test_reject_orphaned_features_and_labels(self):
        site = cold_pairs.locks()["blog.meowrain.cn"]
        for extra in (
            {"pv": 0},
            {"roots": True},
            {"recentMass": float("nan")},
            {"recentMass": 12.1},
            {"homeSha256": "0" * 64},
        ):
            with self.assertRaises(ValueError):
                cadence.check(site["context"] | extra, site["site"]["home"])
        change = deepcopy(site)
        change["primary"]["estimate"] += 1
        with self.assertRaises(ValueError):
            cold_pairs.verify_capture("blog.meowrain.cn", change)

    def test_lock_and_limits(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            data = cold_pairs.locks()
            self.assertEqual(cold_pairs.replay(), load(cold_pairs.RESULTS))
        self.assertIsNone(data["blog.ybyq.wang"]["primary"])
        self.assertIsNone(data["blog.toolka.cn"]["history"][0]["estimate"])
        self.assertEqual(data["blog.toolka.cn"]["primary"], data["blog.toolka.cn"]["challenger"])
        fields = dict(host="a.example", actual=5, estimate=25, low=1, high=28, filing=False)
        self.assertEqual(cold_pairs.compare([fields], [fields])["primary"]["largeErrors"], 1)
        for key, value in (
            ("host", "b.example"),
            ("actual", 6),
            ("filing", True),
            ("estimate", None),
        ):
            with self.assertRaises(ValueError):
                cold_pairs.compare([fields], [fields | {key: value}])

    def test_serving_both_models_makes_no_extra_requests(self):
        origin = "https://test.example/"
        pages = {
            "robots.txt": b"User-agent: *\nDisallow: /sitemap",
            "": b'<a href="/archives/">Blog</a><p>2026-11-01</p><p>2026-10-10</p>',
        }
        requests = []

        def read(url):
            self.assertTrue(url.startswith(origin))
            requests.append(url)
            return pages[url.removeprefix(origin)]

        old = cold_start.receipt(origin, read)
        calls = requests.copy()
        requests.clear()
        label, result = cold_start.lookup(origin, read)
        self.assertEqual(calls, requests)
        self.assertEqual(result["estimate"], old["prediction"]["estimate"])
        self.assertIn("实验", label)
        self.assertEqual(result["experimental"]["model"], "v38-cadence")

    def test_publisher_tier_rejects_missing_dates_and_wrong_scope(self):
        from traffic_watch.signal_sources import STUDIES

        record = load(STUDIES / "cold-publisher-01.json")
        held = cold_pairs.locks()
        result = cold_pairs.reconcile_publisher(record, held)
        self.assertEqual(result["scope"], "publisher-property")
        self.assertIsNone(result["timeZone"])
        self.assertEqual(result["primary"]["actual"], 2018)
        for key, value in [
            ("providerTimeZone", "Asia/Shanghai"),
            ("pageviews", 2019),
            ("daily", {}),
            ("quarterStamps", record["report"]["quarterStamps"][:-1]),
            ("month", "2026-10"),
        ]:
            changed = deepcopy(record)
            changed["report"][key] = value
            with self.assertRaises(ValueError):
                cold_pairs.reconcile_publisher(changed, held)
        changed = deepcopy(record)
        changed["coverage"]["sampledPages"][0]["sameCollector"] = False
        with self.assertRaises(ValueError):
            cold_pairs.reconcile_publisher(changed, held)

    def test_journal_markers_are_a_warning_only(self):
        origin = "https://journal.example/"
        url = origin + "CN/1234-5678/home.shtml"
        pages = {
            origin + "robots.txt": b"User-agent: *\nDisallow: /sitemap",
            origin: ('<script>window.location.href="' + url + '";</script>').encode(),
            url: b'<a href="/archives/">Blog</a><p>2026-11-01</p>',
        }
        old = cold_start.receipt(origin, pages.__getitem__)
        _, result = cold_start.lookup(origin, pages.__getitem__)
        self.assertEqual(result["warning"], "journal-template")
        self.assertEqual(result["estimate"], old["prediction"]["estimate"])


class OwnerPredictions(unittest.TestCase):
    def test_public_invitation_is_replayable_and_contains_no_outcomes(self):
        from traffic_watch import cold_owners as owners

        with patch("socket.getaddrinfo", side_effect=AssertionError):
            inputs = load(owners.CONTEXT)
            locked = owners.freeze(inputs)
            self.assertEqual(locked, load(owners.OUTPUT))
            self.assertEqual(len(locked["sites"]), 92)
            self.assertEqual(sum(s["linkHint"] for s in inputs.values()), 8)
            self.assertEqual(len(owners.controls()), 3)
            host = next(iter(inputs))
            self.assertEqual(
                set(locked["sites"][host]),
                {"primary", "challenger", "homeSha256", "capturedAt", "linkHint"},
            )
            inputs[host]["pageviews"] = 500
            with self.assertRaises(ValueError):
                owners.freeze(inputs)
            inputs.pop(host)
            with self.assertRaises(ValueError):
                owners.freeze(inputs)

    def test_expanded_link_review_does_not_rewrite_the_first_flag(self):
        from traffic_watch.cold_owners import has_link

        raw = '<a href="/panels/"><span title="总访问量">PV</span></a>'.encode()
        self.assertFalse(has_link("example.org", raw))
        self.assertTrue(has_link("example.org", raw, include_icons=True))
