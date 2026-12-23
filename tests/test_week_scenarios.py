"""Calendar arithmetic and the separate post-release sensitivity comparison."""

import unittest
from datetime import date, timedelta

from traffic_watch import previous_month, week_replay
from traffic_watch.io import json_bytes
from traffic_watch.week_scenarios import closest_point, compare, scenarios


def strictly_below(point, pv):
    return 5 * max(point, pv) < 9 * min(point, pv)


class WeekScenariosTest(unittest.TestCase):
    def test_calendar_alignment_including_leap_day(self):
        # Use actual weekdays, independent of the code's 28-day offsets.
        for start in (date(2024, 3, 1), date(2026, 3, 1), date(2026, 5, 1), date(2026, 11, 1)):
            first = (start - timedelta(days=1)).replace(day=1)
            prior = [(first + timedelta(days=i)).isoweekday() for i in range((start - first).days)]
            for length in range(28, 32):
                expected = sum((start + timedelta(days=i)).isoweekday() for i in range(length))
                self.assertEqual(scenarios(prior, length), [expected] * 4)

    def test_conflict_and_ties_do_not_get_rounded_into_hits(self):
        self.assertIsNone(closest_point(45, 25, 81))
        self.assertIsNone(closest_point(1, 1, 2))  # A real solution but no whole PV.
        self.assertEqual(closest_point(5, 5, 9), 6)
        self.assertEqual(closest_point(9, 5, 9), 8)
        self.assertEqual(closest_point(7, 5, 9), 7)
        scale = 10**19
        self.assertEqual(closest_point(1, 5 * scale, 9 * scale), 5 * scale + 1)

    def test_candidate_agrees_with_integer_search(self):
        for low in range(1, 20):
            for high in range(low, 65):
                valid = [
                    x
                    for x in range(1, 2 * low)
                    if strictly_below(x, low) and strictly_below(x, high)
                ]
                for point in (1, low, (low + high) // 2, high, high + 1):
                    expected = min(valid, key=lambda x: abs(x - point), default=None)
                    self.assertEqual(closest_point(point, low, high), expected)

    def test_reject_missing_partial_and_invalid_counts(self):
        for days in (
            [2] * 27,
            [2] * 32,
            [1] * 29 + [0],
            [3] * 30 + [None],
            [4] * 27 + [True],
            [1] * 29 + [1.2],
        ):
            with self.assertRaises(ValueError):
                compare(days, 30)
        for n in (27, 32, 30.0, True):
            with self.assertRaises(ValueError):
                compare([1] * 31, n)
        with self.assertRaises(ValueError):
            previous_month.project([10] * 30)
        for args in ((0, 1, 2), (2, 3, 1), (1, True, 2)):
            with self.assertRaises(ValueError):
                closest_point(*args)

    def test_cli_adds_no_shift_to_the_published_point_or_interval(self):
        samples = {f"{i}.example": 1.3 for i in range(11)}
        for recent, expected in ((3, 53), (4, None)):
            days = [999] * 3 + [1] * 7 + [recent] * 21
            plain = previous_month.forecast("host.example", days, "test", errors=samples)
            extra = previous_month.forecast(
                "host.example", days, "test", errors=samples, include_weeks=True
            )
            check = extra.pop("weekCheck")
            self.assertEqual(plain, extra)
            self.assertEqual(check["weeklyScenarios"], [30] + [30 * recent] * 3)
            self.assertEqual(check["compatibleEstimate"], expected)

    def test_missing_and_zero_days_break_a_pair(self):
        months = {
            "2024-01": [11] * 31,
            "2024-03": [3] * 31,
            "2024-04": [1] * 29 + [0],
            "2024-05": [2] * 31,
        }
        self.assertEqual(list(week_replay.pairs("test.example", months)), [])
        months["2024-02"] = [1] * 29
        rows = list(week_replay.pairs("test.example", months))
        self.assertEqual([r["month"] for r in rows], ["2024-02", "2024-03"])
        months["2024-02"] = [1] * 28
        with self.assertRaises(ValueError):
            list(week_replay.pairs("test.example", months))

    def test_saved_comparison_replays_without_a_network(self):
        result = week_replay.study()
        self.assertEqual(week_replay.OUTPUT.read_bytes(), json_bytes(result))
        self.assertEqual(result["umami"]["all"]["weekday"]["count"], 206)
        self.assertEqual(result["umami"]["all"]["weekday"]["sites"], 44)
        self.assertEqual(result["umami"]["all"]["conflicts"], 29)
        self.assertEqual(result["controls"]["all"]["experiment"]["count"], 23)
        rows = result["pairs"] + result["controlPairs"]
        self.assertEqual(len(rows), len({(r["host"], r["month"]) for r in rows}))
        for r in rows:
            if r["conflict"]:
                self.assertEqual(r["weekday"], r["experiment"])
            else:
                for value in r["weeklyScenarios"]:
                    self.assertTrue(strictly_below(r["experiment"], value))
