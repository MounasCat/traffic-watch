"""Keep the second lock and the original seven-site failures reproducible."""

import unittest
from copy import deepcopy
from dataclasses import replace
from math import log1p, sqrt

from traffic_watch import cn_followup, small_capacity
from traffic_watch.signal_sources import load
from traffic_watch.small_capacity import directory_feature, features, panel, predict
from traffic_watch.small_site import MONTH


class CapacityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.homes, cls.sites, cls.pool = panel()

    def test_two_views_of_a_translated_map(self):
        self.assertEqual(directory_feature(200, 50, 5), log1p(5))
        self.assertEqual(directory_feature(150, 2, 20), log1p(sqrt(90)))
        self.assertEqual(directory_feature(150, 0, 20), log1p(sqrt(130)))
        host = "marxchou.com"
        doc, home = self.sites[host]["map"], self.homes[host]
        untouched = deepcopy(doc)
        a = directory_feature(doc["content"], doc["directories"], home["links"])
        b = directory_feature(doc["topics"], doc["parents"], home["links"])
        self.assertNotEqual(a, b)
        self.assertEqual(features(home, doc)[1][1], (a + b) / 2)
        self.assertEqual(doc, untouched)
        self.assertEqual(features(home, None)[1][0:2], [None, None])

    def test_overlapping_hosts_and_future_labels(self):
        host = "lm520.cc"
        self.assertEqual(set(self.sites[host]["months"]), {MONTH})
        self.assertEqual(len(self.pool), 38)
        home, doc = self.homes[host], self.sites[host]["map"]
        point = predict(host, home, doc, self.pool)
        change = replace(self.pool[host], response=1, actual=1, features=[10**10] * 5)
        self.assertEqual(predict("www." + host, home, doc, self.pool | {host: change}), point)
        sites = deepcopy(self.sites)
        sites[host]["months"]["2026-12"] = {"pageviews": 10**9}
        self.assertEqual(small_capacity.fit_peers(self.homes, sites), self.pool)

    def test_all_locks_including_auxiliary_and_misses(self):
        public, report = cn_followup.build()
        self.assertEqual(public, load(cn_followup.OUTPUT))
        self.assertEqual(report, load(cn_followup.RESULTS))
        self.assertEqual(len(cn_followup.forecasts()), 8)
        for name, n, hits in (("v36", 7, 1), ("withPrior", 7, 6), ("auxiliary", 1, 1)):
            result = report["checks"][name]
            self.assertEqual((result["eligible"], result["hits"]), (n, hits))
        partial = cn_followup.forecasts()
        partial.pop("lm520.cc")
        with self.assertRaisesRegex(ValueError, "every locked"):
            cn_followup.verify(load(cn_followup.INPUT), partial)

    def test_replay_reports_both_tails(self):
        result = small_capacity.replay()
        self.assertEqual(result, load(small_capacity.RESULTS))
        self.assertEqual(result["checks"]["november"]["initial"]["hits"], 22)
        self.assertEqual(result["checks"]["november"]["revised"]["hits"], 25)
        self.assertEqual(result["checks"]["earlier"]["revised"]["hits"], 92)
        self.assertGreater(result["checks"]["reused"]["revised"]["worst"], 10)
