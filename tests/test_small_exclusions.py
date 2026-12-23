"""A missing observation is neither an observed zero nor a scoreable forecast."""

import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from traffic_watch import small_exclusions as review
from traffic_watch.io import json_bytes
from traffic_watch.signal_sources import STUDIES, load

HOST = "blog.temperaturetw.top"


class LockedExclusions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.study = review.build()
        cls.row = cls.study["sites"][HOST]
        cls.frozen = {
            variant: load(STUDIES / f"small-{variant}-14.json")["sites"][HOST]
            for variant in ("lock", "automatic", "components")
        }

    def test_forecasts_retained_without_any_target_score(self):
        self.assertEqual(json_bytes(self.study), review.OUTPUT.read_bytes())
        row = self.row
        self.assertEqual(row["status"], "missing")
        self.assertFalse(row["eligible"])
        self.assertIsNone(row["actual"])
        self.assertFalse({"hits", "error", "pageviews"} & row.keys())
        self.assertEqual(row["batch"], "14")
        self.assertEqual(row["target"]["rawAggregate"], 0)
        self.assertEqual(row["target"]["reported"], {})
        self.assertEqual(row["target"]["observed"], 0)
        self.assertEqual(row["target"]["missingDays"], 30)
        self.assertEqual(row["target"]["explicitZeros"], 0)
        self.assertEqual(row["target"]["reason"], ["missing-days"])
        self.assertEqual(
            row["forecasts"], dict(v33=None, v34=423, v36=433, capacity=492, links=540)
        )
        for variant in ("automatic", "components"):
            decision = row["discovery"][variant]
            self.assertEqual(decision["route"], "absent")
            self.assertEqual(decision["method"], "home-structure")
            self.assertEqual(decision["forecasts"], dict(v36=433, capacity=492))

    def test_four_days_do_not_produce_a_prior_projection(self):
        prior = self.row["prior"]
        self.assertEqual(prior["method"], "insufficient")
        self.assertEqual(prior["observed"], 4)
        self.assertEqual(prior["missingDays"], 27)
        self.assertEqual(prior["explicitZeros"], 0)
        self.assertEqual(sum(prior["reported"].values()), 5)
        self.assertIsNone(prior["point"])
        changed = deepcopy(self.frozen)
        changed["components"]["forecasts"]["v36"] = 5
        with self.assertRaisesRegex(ValueError, "automatic forecast"):
            review.assess(HOST, changed, self.row)

    def test_missing_explicit_zero_and_complete_months_are_distinct(self):
        empty = review.calendar("2026-11", self.row["target"])
        self.assertTrue(empty["reconciled"])
        self.assertFalse(empty["eligible"])
        self.assertEqual(empty["zero"], [])
        full = {f"2026-11-{i:02d}": 0 for i in range(1, 31)}
        zero = review.calendar("2026-11", dict(rawAggregate=0, reported=full))
        self.assertEqual(zero["missing"], [])
        self.assertEqual(len(zero["zero"]), 30)
        self.assertEqual(zero["reason"], ["zero-days"])
        full = dict.fromkeys(full, 1)
        mismatch = review.calendar("2026-11", dict(rawAggregate=29, reported=full))
        self.assertEqual(mismatch["reason"], ["aggregate-mismatch"])
        evidence = dict(self.row, target=dict(rawAggregate=30, reported=full))
        with self.assertRaisesRegex(ValueError, "complete target"):
            review.assess(HOST, self.frozen, evidence)

    def test_rejects_bad_calendar_labels_values_and_duplicate_rows(self):
        for day, value in [
            ("2026-10-31", 5),
            ("2026-11-31", 5),
            ("2026-11-01", False),
            ("2026-11-01", -1),
            ("2026-11-01", 1.0),
        ]:
            with self.subTest(day=day, value=value), self.assertRaises(ValueError):
                review.calendar("2026-11", dict(rawAggregate=5, reported={day: value}))
        row = {"x": "2026-10-04T00:00:00Z", "y": 2}
        with patch.object(
            review, "read_aggregates", return_value=({"pageviews": 4}, {"pageviews": [row, row]})
        ):
            with self.assertRaisesRegex(ValueError, "duplicate"):
                review.read_part({}, HOST, "2026-10", {}, Path("."))

    def test_transfer_batches_and_exclusions_cannot_overlap(self):
        present = set(review.BATCHES)
        for index in (
            review.cn_second_lock.LOCKS,
            review.cn_second_lock.PIPELINES,
            review.cn_second_lock.COMPONENTS,
        ):
            self.assertTrue(present.isdisjoint(index))
            with (
                patch.dict(index, {"14": "digest"}),
                self.assertRaisesRegex(ValueError, "Scored batch"),
            ):
                review.build()

    def test_check_locks_before_opening_target_evidence(self):
        with (
            patch.object(Path, "read_bytes", return_value=b"{}"),
            patch.object(review, "archived") as evidence,
            self.assertRaisesRegex(ValueError, "Changed lock"),
        ):
            review.build(Path("originals"))
        evidence.assert_not_called()
        changed = deepcopy(self.study)
        changed["sites"][HOST]["target"]["reported"]["2026-11-01"] = 0
        with (
            patch.object(review, "locks", return_value=self.frozen),
            patch.object(review, "load", return_value=changed),
            self.assertRaisesRegex(ValueError, "evidence changed"),
        ):
            review.build()
