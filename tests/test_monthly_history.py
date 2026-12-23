"""Complete calendar months must be reproducible without the original network."""

import unittest
from datetime import date

from traffic_watch.monthly_history import (
    OUTPUT,
    aggregate,
    build,
    calendar,
    json_bytes,
    verified_publishers,
    wikimedia,
)


class MonthlyHistoryTests(unittest.TestCase):
    def test_panel_replays_and_omits_partial_december(self):
        export = build()
        self.assertEqual(json_bytes(export), OUTPUT.read_bytes())
        self.assertEqual(len(export["projects"]), 802)
        self.assertEqual(export["months"][0], "2024-01")
        self.assertEqual(export["months"][-1], "2026-11")
        self.assertEqual(export["projects"]["zh.wikipedia.org"][-1], 328023200)
        self.assertEqual(sum(map(len, export["publishers"].values())), 142)
        self.assertEqual(
            sum(x is not None for row in export["projects"].values() for x in row), 27351
        )

    def test_leap_month_gaps_and_real_zero(self):
        months = list(calendar(date(2024, 1, 31), date(2024, 4, 2)))
        self.assertEqual(months, [("2024-02", 1, 30), ("2024-03", 30, 61)])
        values = [400] + [1] * 29 + [0] * 31 + [500, 600]
        self.assertEqual(aggregate(values, months), [29, 0])
        values[29] = None
        self.assertEqual(aggregate(values, months), [None, 0])
        with self.assertRaises(ValueError):
            aggregate(values[:60], months)
        for invalid in [-1, True, 0.5, 2**53]:
            values[29] = invalid
            with self.assertRaises(ValueError):
                aggregate(values, months)

    def test_only_verified_unambiguous_profiles_survive(self):
        current = {
            "start": "2026-11-01",
            "published": [{"domains": ["one.fr"]}, {"domains": ["two.fr", "three.fr"]}],
        }
        row = {"month": "2026-10", "domain": "one.fr", "verified": True, "pv": 100}
        archive = {"excluded": [], "rows": [row, dict(row, verified=False)]}
        self.assertEqual(verified_publishers(archive, current), {"one.fr": {"2026-10": 100}})
        for bad in [row, dict(row, domain="two.fr"), dict(row, month="2026-11")]:
            with self.assertRaises(ValueError):
                verified_publishers(dict(archive, rows=[row, bad]), current)
        with self.assertRaises(ValueError):
            verified_publishers(dict(archive, excluded=["one.fr"]), current)
        with self.assertRaises(ValueError):
            wikimedia(b"modified", {"panelSHA256": "0" * 64})
