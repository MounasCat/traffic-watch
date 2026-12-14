import unittest

import numpy as np

from traffic_watch.pageviews import aggregate, fit, predict, residuals


class PageviewTests(unittest.TestCase):
    def test_root_sum_preserves_missing_signal(self):
        rows = [
            ("www.a.gov", "a.gov", 10, 15, 1000, 140, 80),
            ("news.a.gov", "a.gov", 30, 42, None, 140, 80),
            ("b.gov", "b.gov", 11, 14, None, 250, 50),
            ("c.gov", "c.gov", 10, 40, 100, None, 100),
        ]
        self.assertEqual(
            aggregate(rows, {"a.gov": [140, 80, 1000], "b.gov": [250, 50, 0]}),
            {"a.gov": [140, 80, 1000, 40, 57, True], "b.gov": [250, 50, 0, 11, 14, False]},
        )

    def test_public_predictions_ignore_visits_and_target_columns(self):
        x = np.arange(1, 101, dtype=float).reshape(20, 5)
        weights = [11, -0.2, 0.3, 0.6]
        before = predict(weights, x)
        x[:, 3:] *= 500
        np.testing.assert_allclose(before, predict(weights, x))

    def test_held_out_predictions_do_not_use_their_own_labels(self):
        x = np.arange(1, 101, dtype=float).reshape(20, 5)
        y = np.log(2 * x[:, 3])
        np.testing.assert_allclose(predict(fit(x, y, "visits"), x), y)
        y[0] += 10
        self.assertAlmostEqual(residuals(x, y, "visits")[0], 10)
