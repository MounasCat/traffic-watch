"""Guard the unit of analysis, historical panels, threshold and upper bound."""

import unittest
from fractions import Fraction
from unittest.mock import patch

from traffic_watch import cold_calendar as cal


class CalendarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = cal.observed_rows()
        cls.summary = cal.report(cls.rows)

    def test_public_calendar_contains_only_repeated_sites_and_exact_counts(self):
        sample = cal.web_sample(self.rows)
        self.assertEqual(sample, cal.load(cal.PUBLIC / "cold-calendar.json"))
        self.assertEqual(sample["months"], list(cal.MONTHS))
        self.assertEqual(len(sample["sites"]), 38)
        self.assertEqual(sum(s["filing"] for s in sample["sites"]), 8)
        distinct = {s["host"] for s in sample["sites"]}
        self.assertEqual(len(distinct), 38)
        actual = {(r["host"], r["month"]): r["actual"] for r in self.rows}
        checked = 0
        for site in sample["sites"]:
            self.assertEqual(
                set(site), {"host", "filing", "transfer", "primary", "activity", "months"}
            )
            observed = [actual.get((site["host"], m)) for m in sample["months"]]
            self.assertEqual(site["months"], observed)
            count = sum(n is not None for n in observed)
            self.assertGreaterEqual(count, 2)
            checked += count
        self.assertEqual(checked, 231)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            cal.web_sample([*self.rows, self.rows[0]])

    def test_reconciled_observations(self):
        self.assertEqual(len({r["host"] for r in self.rows}), 45)
        self.assertEqual(len(self.rows), 238)
        self.assertEqual(sum(cal.DAYS[r["month"]] for r in self.rows), 7247)
        self.assertEqual({r["month"] for r in self.rows}, set(cal.MONTHS))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            cal.summary([self.rows[0]] * 2)

    def test_peers_never_become_transfer_hosts(self):
        for group, expected in (
            ("development", (29, 157, 86, 92, 90)),
            ("transfer", (9, 36, 7, 6, 7)),
        ):
            part = self.summary[group]["all"]["beforeNovember"]
            self.assertEqual(
                (
                    part["hosts"],
                    part["hostMonths"],
                    *(part["models"][v]["hits"] for v in cal.MODELS),
                ),
                expected,
            )
        filing = self.summary["transfer"]["filing"]["beforeNovember"]
        self.assertEqual((filing["hosts"], filing["hostMonths"]), (2, 6))
        self.assertEqual(filing["models"]["V40"], dict(hits=1, meanHostHitRate=0.1))

    def test_incomplete_outcomes_and_abstentions_have_distinct_denominators(self):
        data = self.summary["development"]["all"]
        november = data["byMonth"][cal.BASE]["V40"]
        self.assertEqual([november[k] for k in ("eligible", "count", "hits")], [36, 35, 24])
        empty = self.summary["transfer"]["filing"]["byMonth"]["2026-01"]["V40"]
        self.assertEqual((empty["eligible"], empty["hits"]), (0, 0))
        with patch.object(cal.week_replay, "published", wraps=cal.week_replay.published) as load:
            public = load()
            public["2aran.com"]["days"][cal.BASE][0] = 0
            load.return_value = public
            with self.assertRaisesRegex(ValueError, "label"):
                cal.observed_rows()

    def test_rounding_precedes_integer_decision(self):
        self.assertFalse(cal.hit(9, 5))
        self.assertFalse(cal.hit(5, 9))
        self.assertTrue(cal.hit(8, 5))
        self.assertFalse(cal.hit(None, 5))
        self.assertIsNone(cal.scale(None, 31))
        self.assertEqual((cal.scale(15, 31), cal.scale(45, 31)), (16, 46))
        self.assertTrue(cal.hit(1784 * 31, 3318 * 30))
        self.assertFalse(cal.hit(cal.scale(1784, 31), 3318))

    def test_ceiling_is_conservative_with_any_tie_rule(self):
        sample = [dict(actual=2021, month="2026-10"), dict(actual=6789, month=cal.BASE)]
        self.assertEqual(cal.static_ceiling(sample), 1)
        self.assertEqual(cal.static_ceiling([]), 0)
        for pv in (0, None, True, 1.5):
            with self.assertRaisesRegex(ValueError, "positive"):
                cal.static_ceiling([dict(actual=pv, month=cal.BASE)])
        rows = [
            dict(actual=3, month="2026-02"),
            dict(actual=6, month="2026-05"),
            dict(actual=18, month=cal.BASE),
        ]
        bound = cal.static_ceiling(rows)
        self.assertEqual(bound, 2)
        for j in range(1, 121):
            daily = Fraction(j, 120)
            hits = sum(cal.hit(round(daily * cal.DAYS[r["month"]]), r["actual"]) for r in rows)
            self.assertLessEqual(hits, bound)

    def test_no_calendar_can_be_counted_as_an_independent_site(self):
        groups = [self.summary[g]["all"] for g in cal.GROUPS]
        self.assertEqual(sum(g["multipleMonths"] for g in groups), 38)
        limits = [v for g in groups for v in g["staticLimits"].values()]
        self.assertEqual(len(limits), 13)
        self.assertEqual(sum(x["months"] - x["maxHits"] for x in limits), 27)
