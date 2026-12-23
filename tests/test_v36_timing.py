"""Historical July-only projection. No later calendar is an input to lock()."""

import unittest
from copy import deepcopy
from fractions import Fraction

from traffic_watch import v36_timing as model


class TimingTests(unittest.TestCase):
    def setUp(self):
        self.sources = model.sources()
        self.prior = {
            "month": "2026-07",
            "timezone": "Asia/Shanghai",
            "sites": {h: {"reason": "absent"} for h in self.sources},
        }
        self.host = next(iter(self.sources))

    def sample(self, values):
        info = self.sources[self.host]
        return {
            "source": info["source"],
            "region": info["region"],
            "evidence": {"stats": "a" * 64, "daily": "b" * 64},
            "reported": {str(k): v for k, v in values.items()},
            "total": sum(values.values()),
        }

    def test_alignment_and_week_weights(self):
        self.assertEqual(model.weekday({d: 3 for d in range(1, 32)}), 93)
        days = {d: 1 for d in range(4, 32)}
        # July 4, 11, 18, 25 recur on five Saturdays in August.
        for i, w in enumerate((1, 1, 2, 4)):
            values = days | {4 + 7 * i: 9}
            self.assertEqual(model.weekday(values), 31 + 5 * w)
        self.assertEqual(model.weekday(days | {1: 4000}), 31)
        quiet = days | {25: 0}
        self.assertEqual(model.weekday(quiet), round(Fraction(57, 2)))
        del quiet[25]
        self.assertEqual(model.weekday(quiet), 31)
        del quiet[4], quiet[11]
        self.assertIsNone(model.weekday(quiet))
        self.assertIsNone(model.weekday({k: 1 for k in range(1, 25)}))

    def test_eligibility_and_no_unseen_inputs(self):
        self.assertEqual(len(self.sources), 29)
        self.assertEqual(sum(r["automatic"] for r in self.sources.values()), 18)
        self.prior["sites"][self.host] = self.sample({1: 2, 15: 2, 31: 1})
        original = model.lock(self.prior)
        self.assertEqual(original[self.host]["extended"], 5)
        self.assertIsNone(original[self.host]["weekday"])
        self.assertEqual(sum(x["carry"] is not None for x in original.values()), 1)
        self.prior["sites"][self.host] = self.sample({8: 1, 10: 4, 31: 8})
        result = model.lock(self.prior)[self.host]
        self.assertEqual(result["carry"], 13)
        self.assertIsNone(result["extended"])
        self.assertEqual(model.predict(self.sample({})), dict.fromkeys(model.FIELDS))

    def test_scope_changes_rejected(self):
        self.prior["sites"][self.host] = self.sample({1: 3, 18: 8, 26: 4})
        for field, other in (("month", "2026-08"), ("timezone", "UTC"), ("sites", {})):
            with self.assertRaises(ValueError):
                model.lock(self.prior | {field: other})
        for key, value in (
            ("total", 7),
            ("source", "https://cloud.umami.is/share/BadHost1"),
            ("reported", {"32": 15}),
        ):
            changed = deepcopy(self.prior)
            changed["sites"][self.host][key] = value
            with self.assertRaises(ValueError):
                model.lock(changed)

    def test_typical_week_does_not_bypass_the_preceding_support_gates(self):
        full = {n: 1 for n in range(1, 32)}
        values = {4: 2, 11: 7, 18: 14, 26: 100}
        self.assertEqual(model.typical_week(values, 31, 31), 46)
        self.assertEqual(model.typical_week(values | {1: 999}, 31, 30), 45)
        self.assertIsNone(model.typical_week(full, 31, 31))
        self.assertIsNone(model.typical_week(values | {26: 0}, 31, 31))
        self.assertIsNone(model.predict(self.sample(values | {4: 0, 10: 1}))["typicalWeek"])
        self.assertEqual(model.predict(self.sample(values))["typicalWeek"], 46)
        self.assertEqual(model.predict(self.sample(values | {18: 0}))["typicalWeek"], 109)
        with self.assertRaises(ValueError):
            model.typical_week({1: False}, 31, 30)
        with self.assertRaises(ValueError):
            model.typical_week({30: 3}, 29, 31)

    def test_locked_july_decisions_and_outcomes(self):
        result = model.study()
        self.assertEqual(len(result["rows"]), 29)
        self.assertEqual(result["all"]["complete"]["recorded"], 1)
        self.assertEqual(result["all"]["gapped"]["recorded"], 16)
        self.assertEqual(result["all"]["empty"]["hosts"], 12)
        self.assertEqual(result["automatic"]["complete"]["recorded"], 0)
        self.assertEqual(model.load(model.SUMMARY), result)
        self.assertEqual(model.weekday({d: 3 for d in range(1, 32)}, 30), 90)
        self.assertEqual(model.predict(self.sample({1: 10, 11: 11, 30: 10}), 30)["carry"], 30)

    def test_september_scope_excludes_every_pre_screened_month(self):
        eligible, forecasts = model.september_lock()
        blocked = model.load(model.AUGUST_LOCK)["alreadyScreened"]
        self.assertFalse(eligible.keys() & blocked.keys())
        self.assertEqual(eligible.keys() | blocked.keys(), self.sources.keys())
        self.assertEqual(len(eligible), 17)
        self.assertEqual(sum(f["automatic"] for f in forecasts.values()), 11)
        self.assertEqual(sum(f["extended"] is not None for f in forecasts.values()), 5)
        self.assertEqual(forecasts["blog.furry.ist"]["carry"], 168)
        self.assertEqual(forecasts["blog.furry.ist"]["weekday"], 238)
        self.assertEqual(forecasts["blog.furry.ist"]["typicalWeek"], 137)
        self.assertEqual(forecasts["yujingblog.top"]["weekday"], 2538)
        self.assertEqual(forecasts["yujingblog.top"]["typicalWeek"], 2295)
        self.assertIsNone(forecasts["www.owlth.ink"]["extended"])
        self.assertEqual(model.september(), model.load(model.FOLLOW_UP))

    def test_two_distinct_additional_positive_calendars(self):
        sites = model.verified_months()
        self.assertEqual(set(sites), {"blog.qwqsky.top", "yujingblog.top"})
        cases = [
            (host, m, total["pageviews"])
            for host, site in sites.items()
            for m, total in site["months"].items()
        ]
        self.assertCountEqual(
            cases, [("blog.qwqsky.top", "2026-08", 162), ("yujingblog.top", "2026-10", 3889)]
        )
        results = model.september()
        self.assertEqual(results["all"]["combined"]["recorded"], 11)
        self.assertEqual(results["all"]["complete"]["recorded"], 0)
        self.assertEqual(results["all"]["empty"]["hosts"], 6)
