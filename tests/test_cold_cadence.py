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
