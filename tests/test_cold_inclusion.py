"""Check the two calendar scenarios against exact integer counts."""

import math
import unittest

from traffic_watch import cold_inclusion as study


class InclusionTests(unittest.TestCase):
    def test_uniform_dates_match_inclusion_exclusion(self):
        curve = study.uniform()
        d = study.DAYS
        profile = study.by_profile([1] * d)
        for n in range(study.LIMIT + 1):
            numerator = sum((-1) ** j * math.comb(d, j) * (d - j) ** n for j in range(d + 1))
            self.assertEqual(curve[n], numerator / d**n)
            self.assertTrue(math.isclose(profile[n], curve[n], rel_tol=5e-13))

    def test_unequal_dates_match_single_permutation_count(self):
        d = study.DAYS
        counts = list(range(1, d + 1))
        probabilities = study.by_profile(counts)
        self.assertEqual(probabilities[d - 1], 0.0)
        # With exactly d views there must be one on every date.
        exact = math.factorial(d) * math.prod(counts) / sum(counts) ** d
        self.assertTrue(math.isclose(probabilities[d], exact, rel_tol=5e-13))
        # With d + 1 views exactly one day is visited twice.
        self.assertTrue(math.isclose(probabilities[d + 1], exact * (d + 1) / 2, rel_tol=5e-13))

    def test_incomplete_profiles_do_not_silently_enter_the_simulation(self):
        for days in [[1] * 29, [1] * 31, [1] * 29 + [0], [1] * 29 + [True]]:
            with self.assertRaises(ValueError):
                study.by_profile(days)

    def test_historical_panel_uses_every_original_calendar(self):
        data = study.sensitivity()
        self.assertEqual(data["profiles"], 45)
        self.assertEqual(data["month"], "2026-11")
        rows = {r["pageviews"]: r for r in data["rows"]}
        self.assertEqual(len(rows), len(study.COUNTS))
        self.assertAlmostEqual(rows[60]["uniformProbability"], 0.0059841568)
        self.assertAlmostEqual(rows[60]["medianProfileProbability"], 0.0001826801)
        self.assertAlmostEqual(rows[120]["medianProfileProbability"], 0.1212158)
