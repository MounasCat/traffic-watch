"""The lock, archived numerical input and scope must agree without a network."""

import unittest
from copy import deepcopy
from unittest.mock import patch

from traffic_watch import cold_replay, counter_51
from traffic_watch.signal_sources import STUDIES, load


class ColdReplayTests(unittest.TestCase):
    def test_offline_numeric_replay_keeps_unsupported_hosts(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            result = cold_replay.replay()
        self.assertEqual(result, load(cold_replay.RESULTS))
        expected = {"site": (36, 35, 23), "source": (36, 33, 22), "transfer": (9, 9, 4)}
        for name, counts in expected.items():
            report = result["historical"][name]["all"]
            self.assertEqual((report["eligible"], report["count"], report["hits"]), counts)
        self.assertEqual(result["historical"]["transfer"]["all"]["median"], 1.8)
        self.assertEqual(result["journalPilot"]["publishers"], 1)
        self.assertEqual(result["journalPilot"]["score"]["hits"], 0)
        self.assertIsNone(result["journalPilot"]["timeZone"])

    def test_abstention_and_equality_are_misses(self):
        def point(n):
            return dict(estimate=n, low=1, high=999)

        records = [
            cold_replay.observation(f"h{n}.example", False, 504, result)
            for n, result in enumerate([point(280), None, point(281)])
        ]
        score = cold_replay.summary(records)
        self.assertEqual(
            [score[k] for k in ("eligible", "count", "hits", "inInterval")], [3, 2, 1, 2]
        )
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            cold_replay.summary(records + [dict(records[0], host="www.h0.example")])
        for error in ({"estimate": True}, {"actual": 0}, {"high": 100}):
            with self.assertRaises(ValueError):
                cold_replay.summary([records[0] | error])

    def test_calendar_and_host_cannot_be_replaced_by_project_total(self):
        site = load(STUDIES / "cold-journal-observations.json")["sites"][0]
        result = counter_51.reconcile(site)
        self.assertNotEqual(result["hostPageviews"], result["projectPageviews"])
        for key in ("daily", "propertyDaily"):
            changed = deepcopy(site)
            changed[key].pop("2026-11-01")
            with self.assertRaises(ValueError):
                counter_51.reconcile(changed)
        with self.assertRaises(ValueError):
            counter_51.reconcile(dict(site, domainPv=site["wholePropertyPv"]))
        with self.assertRaises(ValueError):
            counter_51.summarize(site)
