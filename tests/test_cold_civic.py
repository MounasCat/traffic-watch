"""The monthly bulletin is a rounded, cross-sector comparison, not a new trial."""

import unittest
from copy import deepcopy
from unittest.mock import patch

from traffic_watch import cold_civic
from traffic_watch.small_snapshot import load_snapshot


class MunicipalControl(unittest.TestCase):
    def test_unchanged_precommit_and_approximate_portal_total(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            summary = cold_civic.verify()
        self.assertEqual(summary["approximatePV"], 131000)
        self.assertEqual(
            summary["estimates"], {"primary": 7678, "challenger": 7678, "department": 145042}
        )

    def test_no_visitor_substitution_or_time_leakage(self):
        original = load_snapshot(cold_civic.REVIEW)
        lock = load_snapshot(cold_civic.LOCK)
        for change in (
            lambda r: r.update(exactHost=True),
            lambda r: r.update(metric="网站浏览人数（万人）"),
            lambda r: r.update(multiplier=1000),
            lambda r: r.update(month="2026-11"),
            lambda r: r.update(approximate=False),
            lambda r: r["chart"].update(readAt="2026-12-27T19:51:09Z"),
        ):
            row = deepcopy(original)
            change(row)
            with self.assertRaises(ValueError):
                cold_civic.evidence(lock, row)

    def test_read_only_the_pv_column_and_require_every_month(self):
        rows = [
            f'year: "{n // 12}", month: "{n % 12 + 1}月", batch: "", '
            f'affiliation: "网站浏览次数（万次）", datavalue: "1.2"'
            for n in range(2022 * 12 + 6, 2026 * 12 + 10)
        ]
        example = "\n".join(rows)
        visitors = example.replace("次数", "人数").replace("1.2", "7.5")
        self.assertEqual(cold_civic.chart((example + visitors).encode()), "1.2")
        for invalid in (visitors, example + rows[0], example.replace(rows[-1], "")):
            with self.assertRaises(ValueError):
                cold_civic.chart(invalid.encode())
