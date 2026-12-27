"""Keep research-only V40 numbers separate from previously locked results."""

import unittest
from math import log1p
from unittest.mock import patch

from traffic_watch import cold_activity, cold_activity_study, cold_cadence, cold_selection
from traffic_watch.small_snapshot import load_snapshot


class ActivityTests(unittest.TestCase):
    def test_missing_maps_sparse_group_and_non_mutating_transform(self):
        signals = cold_cadence.HomeContext(1, 2, 4.0)
        x = [None, None, log1p(8), log1p(22), log1p(3)]
        adjusted = cold_activity.adjust(False, x, signals)
        self.assertEqual(adjusted, [None, None, log1p(8), log1p(3), log1p(4)])
        self.assertEqual(cold_activity.adjust(True, x, signals), x)
        self.assertEqual(x[3], log1p(22))
        x[0] = log1p(51)
        x[4] = log1p(5)
        updated = cold_activity.adjust(False, x, signals)
        self.assertAlmostEqual(updated[0], log1p(59))
        self.assertEqual(updated[4], x[4])

    def test_selection_uses_inner_sources_and_keeps_outer_abstentions(self):
        self.assertEqual(len(cold_selection.GRID), 72)
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            choices, rows = cold_selection.replay()
        self.assertEqual(choices["transfer"], ("average", "original", "same"))
        self.assertEqual(len(rows), len({r["host"] for r in rows}))
        self.assertEqual(sum(r["estimate"] is not None for r in rows), 42)
        hits = [
            r
            for r in rows
            if (n := r["estimate"]) and 5 * max(n, r["actual"]) < 9 * min(n, r["actual"])
        ]
        self.assertEqual(len(hits), 24)
        self.assertEqual(sum(r["source"] == "transfer" for r in hits), 3)

    def test_grid_implements_the_named_rules(self):
        x = [log1p(7), log1p(2), log1p(11), log1p(3), log1p(6)]
        signals = cold_cadence.HomeContext(1, 3, 2.0)
        for candidate, transform in (
            (("sum", "original", "same"), cold_cadence.adjust),
            (("max", "add", "same"), cold_activity.adjust),
        ):
            calculated = cold_selection.transform(x, signals, candidate)
            self.assertEqual(calculated, transform(False, x, signals))

    def test_every_original_invitation_preserves_support_without_seeing_outcomes(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            result = cold_activity_study.invitations()
        self.assertEqual(result, load_snapshot(cold_activity_study.LOCK))
        sites = result["sites"]
        self.assertEqual(len(sites), 177)
        self.assertEqual(sum(v["point"] is not None for v in sites.values()), 169)
        for row in sites.values():
            self.assertEqual(set(row), {"batch", "homeSha256", "point"})
            if row["point"] is not None:
                self.assertEqual(set(row["point"]), {"estimate", "low", "high", "caution"})

    def test_historical_rows_with_original_abstentions_and_source_exclusions(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            result = cold_activity_study.historical()
        self.assertEqual(result, load_snapshot(cold_activity_study.REPLAY))
        panels = list(cold_activity_study.compare(result["rows"]))
        self.assertEqual([r[0] for r in panels], ["site", "source", "transfer"])
        self.assertEqual([r[-1]["all"]["eligible"] for r in panels], [45, 45, 9])
        self.assertEqual([r[-1]["all"]["count"] for r in panels], [44, 42, 9])
        self.assertEqual([r[-1]["all"]["hits"] for r in panels], [30, 27, 6])
        self.assertEqual([r[-1]["largeErrors"] for r in panels], [5, 5, 1])
        # Two transfer points miss if the threshold drops from 1.80 to 1.79.
        pairs = [(r["estimate"], r["actual"]) for r in result["rows"]["transfer"]]
        self.assertEqual(sum(100 * max(a, b) < 179 * min(a, b) for a, b in pairs), 4)
