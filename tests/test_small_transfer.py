"""Preserve the locked holdout, abstentions and evidence boundaries."""

import unittest
from copy import deepcopy

from traffic_watch import (
    cn_discovery,
    cn_followup,
    cn_history,
    cn_second_lock,
    small_graph,
)
from traffic_watch.cn_verified import point_metrics
from traffic_watch.signal_sources import load


class SmallTransferTest(unittest.TestCase):
    def test_replacement_requires_distinct_complete_better_predictions(self):
        choose = cn_second_lock.eligible_to_replace
        rows = [dict(host=f"{i}.example", actual=100, v36=180, capacity=179) for i in range(5)]
        self.assertTrue(choose(rows))
        self.assertEqual(point_metrics(rows, "v36")["hits"], 0)
        self.assertEqual(point_metrics(rows, "capacity")["hits"], 5)
        self.assertFalse(choose(rows[:4]))
        self.assertFalse(choose(rows[:4] + [rows[0]]))
        self.assertFalse(choose([dict(r, capacity=180) for r in rows]))
        # Four improved predictions and one new tail failure still fail the gate.
        self.assertFalse(choose(rows[:4] + [dict(rows[4], capacity=1000)]))
        for key in ("capacity", "v36"):
            partial = rows[:4] + [dict(rows[4], **{key: None})]
            self.assertFalse(choose(partial))
            self.assertEqual(point_metrics(partial, key)["eligible"], 5)
            self.assertEqual(point_metrics(partial, key)["count"], 4)

    def test_all_frozen_predictions_and_older_observations_replay(self):
        public, report = cn_second_lock.build()
        self.assertEqual(public, load(cn_second_lock.OUTPUT))
        self.assertEqual(report, load(cn_second_lock.RESULTS))
        locked = cn_followup.forecasts(cn_second_lock.LOCKS)
        self.assertEqual({r["host"] for r in report["rows"]}, set(locked))
        self.assertTrue({"macin.org", "miku.top", "www.oxue.de"} <= locked.keys())
        earlier = cn_second_lock.before_transfer()
        for row in public["rows"]:
            if row["host"] in earlier:
                self.assertNotIn(row["period"], earlier[row["host"]]["months"])
        with self.assertRaises(ValueError):
            cn_followup.forecasts({"06": "0" * 64})

    def test_backfill_cannot_duplicate_or_alias_an_existing_month(self):
        bundle = load(cn_second_lock.BACKFILL)
        sites = cn_second_lock.before_transfer()
        first = bundle["observations"][0]
        for patch in ({}, {"host": "www." + first["host"]}):
            copy = deepcopy(bundle)
            copy["observations"].append(first | patch)
            with self.assertRaises(ValueError):
                cn_history.validate(copy, sites)

    def test_discovery_replay_fails_closed_without_the_link(self):
        cn_discovery.verify()
        published = load(cn_discovery.RESULTS)
        routes = {r["host"]: "absent" for r in published["rows"]}
        records = cn_discovery.replay(routes=routes)["rows"]
        for row in records:
            self.assertIsNone(row["discoverable"])
            self.assertEqual(row["automatic"], row["cold"])
        with self.assertRaises(ValueError):
            cn_discovery.replay(routes={})
        with self.assertRaises(ValueError):
            cn_discovery.replay(routes=routes | {"macin.org": "github"})
        with self.assertRaises(ValueError):
            cn_discovery.replay(routes=routes | {"blog.baka86.love": "linked"})

    def test_graph_experiment_keeps_missing_hosts(self):
        stored = load(small_graph.RESULTS)
        self.assertEqual(stored, small_graph.replay(stored["ranks"]))
        for trial in stored["checks"].values():
            self.assertEqual(trial["november"]["eligible"], 38)
            self.assertEqual(trial["earlier"]["eligible"], 167)
        for data in ({"outside.example": [1, 2]}, {"imsuk.cn": [True, 2]}):
            with self.assertRaises(ValueError):
                small_graph.replay(data)
