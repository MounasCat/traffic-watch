"""Public guest chart validation and provenance tests. No live traffic."""

import json
import unittest
from datetime import date

from traffic_watch import statcounter_projects as projects
from traffic_watch.rate_history import forecast
from traffic_watch.signal_sources import load


class GuestChartTests(unittest.TestCase):
    def test_preserves_explicit_zero_and_never_uses_visitors_as_pageviews(self):
        payload = dict(
            daily_start="2026-10-30",
            daily_keys=projects.COLUMNS,
            daily=[["8", 7, 6, 5, 4], [0, 0, 0, 0, 0]],
            monthly=[dict(visitors=9999)],
        )

        def parse(**changes):
            return projects.daily(json.dumps(payload | changes), "2026-10-30", "2026-10-31")

        result = parse()
        self.assertEqual(result, {date(2026, 10, 30): 8, date(2026, 10, 31): 0})
        for changes in [
            dict(daily_start="2026-10-29"),
            dict(daily_keys=list(reversed(projects.COLUMNS))),
            dict(daily=payload["daily"][:1]),
            dict(daily=[[], []]),
            dict(monthly=[dict(pageviews=100)]),
            *(dict(daily=[[v, 7, 6, 5, 4]] * 2) for v in (False, "", None, -1, 2.0, "2e3")),
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                parse(**changes)
        with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
            projects.daily('{"daily":[],"daily":[]}', "2026-10-30", "2026-10-31")

    def test_zero_months_stay_in_study_and_do_not_become_lookup_estimates(self):
        public, report = projects.build()
        self.assertEqual(load(projects.RESULTS), report)
        self.assertEqual(sum(len(s["months"]) for s in public.values()), 225)
        self.assertEqual(sum(len(s["recordedZero"]) for s in report["byHost"].values()), 6)
        for host, series in public.items():
            self.assertEqual(series["scope"], "counter-project")
            self.assertIsNone(series["timeZone"])
            self.assertEqual(series["positiveDays"].keys(), series["months"].keys())
            for key in report["byHost"][host]["recordedZero"]:
                self.assertNotIn(key, series["months"])
        self.assertEqual(report["rolling"]["previous"]["count"], 203)
        self.assertEqual(report["rolling"]["previous"]["hits"], 146)
        self.assertEqual(report["rolling"]["blend"]["hits"], 148)
        small = next(row for row in report["november"] if row["host"] == "devexp.cn")
        self.assertIsNone(small["weekday"])
        self.assertIsNone(small["revised"])
        self.assertEqual(small["sensitivity"], 7)

    def test_only_preceding_positive_months_qualify_for_the_rate_comparison(self):
        past = {"2023-12": 31, "2024-01": 31, "2024-02": 29}
        expected = {"previous": 31, "blend": 31}
        self.assertEqual(forecast(past | {"2024-03": 90000}, "2024-03"), expected)
        for key in past:
            self.assertIsNone(forecast(past | {key: 0}, "2024-03"))
            self.assertIsNone(forecast({k: v for k, v in past.items() if k != key}, "2024-03"))
            for value in [False, 0.0, -1, "0"]:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    forecast(past | {key: value}, "2024-03")
