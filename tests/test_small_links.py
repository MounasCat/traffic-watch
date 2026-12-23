"""Reproduce the supplementary link study without requests or raw web archives."""

import unittest
from copy import deepcopy
from dataclasses import replace
from math import log1p
from unittest.mock import patch

from traffic_watch import small_capacity, small_links
from traffic_watch.signal_sources import load
from traffic_watch.small_links import link_feature, link_mix, predict
from traffic_watch.small_site import home_signals


class PublicLinksTests(unittest.TestCase):
    def test_boilerplate_overlap_and_contact_hosts(self):
        raw = b"""
        <a href="https://www.story.example/content">story</a>
        <a href="https://t.me/foo">public feed</a><a href="https://t.me/bar">group</a>
        <a href="https://t.me.example.net/">lookalike</a>
        <a href="https://site.example/">home</a><a href="https://x@discord.gg/">user</a>
        <a href="http://qun.qq.com/">insecure</a><a href="https://[broken">invalid</a>
        <div class="powered-by"><a href="//tool.example/">powered</a></div>
        <footer>
          <a href="https://story.example/">also in body</a>
          <a href="https://tool.example/">duplicate</a>
          <a href="https://vendor.example/">vendor</a>
        </footer>
        """
        self.assertEqual(link_mix(raw, "site.example"), {"creditOnly": 2, "chatOrigins": 1})
        self.assertEqual(
            link_mix(b'<a href="/">Home</a>', "site.example"), {"creditOnly": 0, "chatOrigins": 0}
        )

    def test_ignores_counter_text_scripts_and_identifiers(self):
        raw = b'<a href="https://t.me/bot">Community</a>'
        a = raw + b'<script id="abc">views=100001</script><p>PV 513</p>'
        b = raw + b'<script id="xyz">views=2</script><p>PV 99</p>'
        self.assertEqual(link_mix(a, "site.example"), link_mix(b, "site.example"))

    def test_numeric_range_and_schema(self):
        mix = {"creditOnly": 3, "chatOrigins": 1}
        self.assertEqual(link_feature({"external": 5}, mix), log1p(4.5))
        for invalid in (
            mix | {"creditOnly": -1},
            mix | {"chatOrigins": False},
            mix | {"creditOnly": 6},
            mix | {"chatOrigins": 5},
            mix | {"pageviews": 1000},
            {},
        ):
            with self.subTest(mix=invalid), self.assertRaises(ValueError):
                link_feature({"external": 5}, invalid)


class LinkReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.homes, cls.sites, cls.pool = small_links.panel()

    def test_only_external_dimension_changes(self):
        self.assertEqual((len(self.homes), len(self.pool)), (44, 38))
        counts = load(small_links.INPUT)
        self.assertEqual(counts.keys(), self.homes.keys())
        for host, home in self.homes.items():
            self.assertEqual(counts[host], dict(home["mix"], homeSha256=home["homeSha256"]))
            snapshot = self.sites[host].get("map")
            group, old = small_capacity.features(home, snapshot)
            new_group, new = small_links.features(home, snapshot)
            self.assertEqual(group, new_group)
            self.assertEqual(old[:3] + old[4:], new[:3] + new[4:])
            if host in self.pool:
                self.assertEqual(new, self.pool[host].features)

    def test_no_requests_alias_or_target_labels(self):
        host = next(h for h, p in self.pool.items() if not p.landing and not h.startswith("www."))
        raw = b'<a href="/archive/">Archive</a><footer><a href="https://vendor.example/"></a></footer>'
        home = home_signals(raw, host)
        doc = dict(
            pages=25, content=20, directories=2, links=home["links"], homeSha256=home["homeSha256"]
        )
        saved = deepcopy((home, doc))
        with patch("socket.getaddrinfo", side_effect=AssertionError("network access")):
            expected = predict(host, home, doc, raw, self.pool)
            changed = replace(self.pool[host], response=1, actual=1, features=[10**8] * 5)
            result = predict("www." + host, home, doc, raw, self.pool | {host: changed})
            self.assertEqual(expected, result)
            with patch.object(
                small_links, "panel", return_value=(self.homes, self.sites, self.pool)
            ):
                self.assertEqual(predict(host, home, doc, raw), expected)
            no_map = predict(host, home, None, raw, self.pool)
            self.assertEqual(no_map["caution"], "no-map")
        self.assertEqual((home, doc), saved)
        for forged in (
            home | {"external": 1000},
            home | {"pageviews": 1},
            home | {"mix": {"creditOnly": 0, "chatOrigins": 0}},
        ):
            with self.assertRaises(ValueError):
                predict(host, forged, doc, raw, self.pool)
        with self.assertRaises(ValueError):
            predict(host, home, doc, raw + b" ", self.pool)

    def test_replay_shape_folds_and_reference(self):
        report = small_links.replay()
        self.assertEqual(report, load(small_links.RESULTS))
        before = load(small_capacity.RESULTS)
        for group in ("november", "earlier"):
            self.assertEqual(
                [r["capacity"] for r in report[group]], [r["revised"] for r in before[group]]
            )
        for group, n, hits in (
            ("november", 38, 26),
            ("earlier", 167, 92),
            ("legacy", 31, 23),
            ("byBatch", 38, 24),
            ("reused", 7, 3),
            ("filing", 8, 5),
        ):
            score = report["checks"][group]["links"]
            self.assertEqual((score["count"], score["hits"]), (n, hits))
        self.assertEqual({r["host"] for r in report["byBatch"]}, set(self.pool))
        for row in report["byBatch"]:
            held = {r["host"] for r in report["byBatch"] if r["batch"] == row["batch"]}
            group = self.pool[row["host"]].landing
            count = sum(p.landing == group for h, p in self.pool.items() if h not in held)
            self.assertEqual(row["capacity"]["sites"], count)
            self.assertEqual(row["links"]["sites"], count)
