"""Tests for the offline, group-excluded public reference screen."""

import unittest
from unittest.mock import patch

from traffic_watch import cold_citations as study


class CitationStudyTests(unittest.TestCase):
    def test_zeros_and_sparse_evidence_preserve_the_baseline(self):
        donors = [(100, 0)] * 3 + [(900, 2)] * 4
        self.assertEqual(study.adjust(10, 3, donors), 10)
        donors.append((900, 2))
        self.assertIsNone(study.adjust(None, 4, donors))
        self.assertEqual(study.adjust(10, 0, donors), 10)
        self.assertEqual(study.adjust(10, 3, donors), 1350)
        self.assertEqual(study.adjust(150, 3, donors, soften=True), 450)
        self.assertEqual(study.adjust(1600, 3, donors), 1600)

    def test_include_all_ties_at_the_fifth_donor(self):
        high = [(600, 3)] * 2
        tied = [(200, 2)] * 3 + [(20, 2)] * 3
        data = high + tied + [(4000, 1)]
        self.assertEqual(study.adjust(10, 4, data), 40)
        self.assertEqual(study.adjust(10, 4, reversed(data)), 40)

    def test_public_references_are_bounded(self):
        for values in ([True, 0], [0, 1], [3, False], [101, 1], [1, -1]):
            with self.assertRaises(ValueError):
                study.matches(values, 100)

    def test_issue_coverage_and_sensitivity_to_one_author(self):
        refs = study.issue_authors()
        self.assertEqual(len(refs), 45)
        self.assertEqual(sum(n > 0 for n in refs.values()), 9)
        self.assertEqual(refs["blog.0y.hk"], 2)
        # One fewer qualifying account on this host erases both extra hits.
        refs["blog.0y.hk"] -= 1
        with patch.object(study, "issue_authors", return_value=refs):
            hits = {
                split: results["after"]["hits"]
                for channel, model, split, results in study.replay()
                if (channel, model) == ("issue-authors", "v40")
            }
        self.assertEqual((hits["byHost"], hits["bySource"]), (30, 27))

    def test_archived_screen_never_changes_coverage(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            rows = list(study.replay())
        self.assertEqual(len(rows), 30)
        for cap, model, split, scores in rows:
            before = scores["before"]
            for after in scores.values():
                self.assertEqual(before["eligible"], after["eligible"])
                self.assertEqual(before["count"], after["count"])
            if (cap, model, split) == (55, "v38", "byHost"):
                self.assertEqual(scores["after"]["hits"], 28)
                self.assertEqual(scores["after"]["largeErrors"], 1)
            if (cap, model, split) == (100, "v38", "byHost"):
                self.assertEqual(scores["after"]["hits"], 27)
                self.assertEqual(scores["softened"]["hits"], 29)
                self.assertEqual(scores["softened"]["largeErrors"], 2)
            if (cap, model, split) == ("issue-authors", "v40", "byHost"):
                self.assertEqual(scores["after"]["hits"], 31)
                self.assertEqual(scores["softened"]["hits"], 30)
            if (cap, model, split) == ("issue-authors", "v40", "bySource"):
                self.assertEqual(scores["after"]["hits"], 28)
                self.assertEqual(scores["after"]["largeErrors"], 4)
