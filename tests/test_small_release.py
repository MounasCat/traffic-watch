"""Check released V36 snapshots without networking or undisclosed response bodies."""

import unittest
from copy import deepcopy
from hashlib import sha256
from unittest.mock import patch

from traffic_watch import (
    benchmark,
    cn_second_lock,
    publisher_series,
    small_current,
    small_examples,
    small_network,
    small_public,
)
from traffic_watch.signal_sources import load
from traffic_watch.small_snapshot import load_snapshot


class ReleaseTests(unittest.TestCase):
    def test_dated_live_runs_keep_the_original_network_failure(self):
        log = load(small_network.LOG)
        self.assertEqual(
            sha256(small_network.LOG.read_bytes()).hexdigest(), small_network.LOG_SHA256
        )
        self.assertEqual(small_network.verify(log["runs"]), log["checks"])
        self.assertEqual(log["checks"]["initial"]["eligible"], 12)
        self.assertEqual(log["checks"]["initial"]["count"], 11)
        self.assertEqual(log["checks"]["initial"]["hits"], 10)
        self.assertEqual(log["checks"]["recheck"]["eligible"], 16)
        self.assertEqual(log["checks"]["recheck"]["hits"], 16)
        for field in ("initial", "recheck"):
            changed = deepcopy(log["runs"])
            changed[field].pop()
            with self.assertRaises(ValueError):
                small_network.verify(changed)
        for bad in (
            {"priorSha256": ["0" * 64] * 2},
            {"responses": []},
            {"session": "dummy"},
            {"estimate": 0},
            {"started": "2026-12-23T12:00:00+00:00"},
        ):
            changed = deepcopy(log["runs"])
            next(r for r in changed["recheck"] if r["host"] == "cxhello.top").update(bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                small_network.verify(changed)

    @patch("socket.getaddrinfo", side_effect=AssertionError("offline study"))
    def test_published_estimates_and_coverage(self, _dns):
        self.assertTrue(load(cn_second_lock.RESULTS)["checks"]["replace"])
        report = small_current.build()
        self.assertEqual(report, load(small_current.RESULTS))
        table = benchmark.build()
        self.assertEqual(table, load(benchmark.OUTPUT))
        hosts = {r["host"] for r in report["rows"]}
        self.assertEqual({r["host"] for r in table}, hosts)
        self.assertNotIn("www.imhaoliu.com", hosts)
        cloud = next(r for r in table if r["host"] == "cxhello.top")
        self.assertEqual(
            [cloud[k] for k in ("automatic", "latest", "replay", "actual")], [496, 281, 281, 296]
        )
        self.assertEqual(small_public.replay(), load(small_public.RESULTS))
        public, _ = small_examples.build(load_snapshot(small_examples.INPUT))
        self.assertEqual(public, load(small_examples.OUTPUT))
        self.assertFalse(hosts.intersection(public))

    def test_properties_keep_reporting_boundaries(self):
        series = publisher_series.build()
        self.assertEqual(series, load(publisher_series.OUTPUT))
        self.assertEqual(series["xuanwo.io"]["scope"], "publisher-property")
        self.assertEqual(series["xuanwo.io"]["months"]["2026-11"], 2227)
        self.assertEqual(series["nextfield.top"]["scope"], "edge-zone")
        self.assertEqual(series["nextfield.top"]["timeZone"], "UTC")
        self.assertTrue(
            all(row["months"] and row["catalog"].startswith("https://") for row in series.values())
        )
