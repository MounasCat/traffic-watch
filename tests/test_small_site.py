"""V34 estimates must survive a missing map and never learn from the held-out domain."""

import unittest
from copy import deepcopy
from dataclasses import replace
from urllib.error import HTTPError

from traffic_watch.cn_history import metrics
from traffic_watch.signal_sources import load
from traffic_watch.sitemap_month import lookup
from traffic_watch.small_replay import RESULTS, build, calibration, predict
from traffic_watch.small_site import (
    AS_OF,
    Forecast,
    design,
    home_signals,
    training,
    validate_home,
)


class SmallSiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.homes, cls.sites, cls.pool = calibration()

    def test_home_boundary_and_urls(self):
        raw = """
            <html><head><script>2026-11-30</script></head><body><time datetime="2026-11-05T00:00">ago</time>
            <a href="/archives/">2026 年 11 月 22 日</a> <a href="/archives/#top">2026/11/22</a>
            <a href="//other.org/post">2026-12-01</a><a href="https://www.other.org/">2026-02-30</a>
            <template>2026-11-29</template><noscript>2026-11-28</noscript><style>2026.11.27</style>
            <a href="https://person@skip.org/">private</a>
            <a href="mailto:web@example.org">2026.11.02</a>
            </body></html>""".encode()
        home = home_signals(raw, "blog.example", AS_OF)
        self.assertEqual((home["links"], home["external"]), (1, 1))
        self.assertEqual((home["datedDays"], home["daysSince"]), (3, 8))
        self.assertTrue(home["archive"])
        self.assertFalse(design(home)[0])
        for patch in [
            dict(daysSince=-1),
            dict(datedDays=False),
            dict(archive=1),
            dict(pageviews=1234),
            dict(homeSha256="f" * 64),
            dict(daysSince=None),
        ]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                validate_home(home | patch, home["homeSha256"])

    def test_reproduces_all_cases_without_external_access(self):
        report = build()
        self.assertEqual(report, load(RESULTS))
        for key, n, hits in [
            ("november", 24, 15),
            ("filing", 6, 4),
            ("feed", 19, 13),
            ("sparse", 5, 2),
            ("noMap", 5, 3),
            ("oldPaired", 17, 10),
            ("newPaired", 17, 11),
            ("earlier", 142, 73),
        ]:
            check = report["checks"][key]
            self.assertEqual((check["count"], check["hits"]), (n, hits))
        for row in report["november"] + report["earlier"]:
            self.assertTrue(0 < row["low"] <= row["estimate"] <= row["high"])
        # Exactly 1.8x never qualifies, even after formatting.
        test = dict(report["november"][0], actual=100, estimate=180)
        self.assertEqual(metrics([test])["hits"], 0)

    def test_target_alias_cannot_change_fit_range_or_preprocessing(self):
        for host in ("pengs.top", "lailai.one", "aerp.top"):
            home = self.homes[host]
            snapshot = self.sites[host].get("map")
            before = predict(host, home, snapshot, self.pool)
            altered = deepcopy(self.sites)
            for row in altered[host]["months"].values():
                row["pageviews"] = 10**9
            pool = training(self.homes, altered)
            pool[host] = replace(pool[host], features=[999.0] * 5)
            self.assertEqual(before, predict("www." + host, home, snapshot, pool))
        model = Forecast(self.pool, False)
        with self.assertRaises(ValueError):
            model.predict("www.aerp.top", self.homes["aerp.top"])
        with self.assertRaises(ValueError):
            model.predict("wrong.example", self.homes["lailai.one"])
        with self.assertRaises(ValueError):
            training(
                self.homes | {"www.aerp.top": home},
                self.sites | {"www.aerp.top": self.sites["aerp.top"]},
            )

    def test_dated_home_without_sitemap(self):
        seen = []
        raw = b'<body><a href="/a/">2026-11-30</a><a href="/b/">2026-11-28</a></body>'

        def fetch(url):
            seen.append(url)
            if url.endswith("/"):
                return raw
            raise HTTPError(url, 404, "No map", None, None)

        label, result = lookup("https://small.example/", fetch)
        self.assertEqual(
            seen, ["https://small.example/" + p for p in ("", "sitemap.xml", "sitemap-index.xml")]
        )
        self.assertIn("试算", label)
        self.assertIsNone(result["pages"])
        self.assertEqual(result["group"], "feed")
        self.assertEqual(result["daysSince"], 0)
        self.assertEqual(result["sites"], 32)
        self.assertEqual(result["model"], "home-structure")
        self.assertEqual(result["caution"], "no-map")
        raw = b"<html><body>Please enable Javascript</body></html>"
        with self.assertRaisesRegex(ValueError, "内容太少"):
            lookup("small.example", fetch)

    def test_bad_map_cannot_expand_the_network_boundary(self):
        seen = []

        def fetch(url):
            seen.append(url)
            if url.endswith("/"):
                return b'<a href="/archives/">Articles</a>'
            return b"<sitemapindex><sitemap><loc>https://other.example/sitemap.xml</loc></sitemap></sitemapindex>"

        _, result = lookup("unknown.example", fetch)
        self.assertIsNone(result["pages"])
        self.assertEqual(seen, ["https://unknown.example/", "https://unknown.example/sitemap.xml"])
        with self.assertRaises(ValueError):
            lookup("bad.example@other.example", self.fail)
