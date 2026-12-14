from unittest import TestCase

import numpy as np
from threadpoolctl import threadpool_limits

from traffic_watch.config import read_settings
from traffic_watch.detector import fit_bands, make_features
from traffic_watch.metrics import evaluate_events


class EvaluationTest(TestCase):
    def test_future_values_and_sampling_cadence_do_not_change_earlier_predictions(self):
        policy = read_settings().evaluation
        epochs = np.arange(260) * 3600
        series = 200 + 40 * np.sin(2 * np.pi * np.arange(len(epochs)) / 24)
        changed = series.copy()
        changed[210:] *= 5

        with threadpool_limits(limits=2):
            cutoff, original = fit_bands(series, epochs, policy)
            changed_cutoff, perturbed = fit_bands(changed, epochs, policy)

        self.assertEqual(cutoff, changed_cutoff)
        for name in policy.methods:
            with self.subTest(name=name):
                before, after = original[name], perturbed[name]
                np.testing.assert_allclose(before.expected[:211], after.expected[:211])
                for field in ("lower", "upper"):
                    original_band = before.bands[policy.operating_point]
                    new_band = after.bands[policy.operating_point]
                    np.testing.assert_allclose(
                        getattr(original_band, field)[:211], getattr(new_band, field)[:211]
                    )

        uneven = epochs.copy()
        uneven[104:] += np.arange(len(uneven) - 104) * 3600
        original_features = make_features(series, epochs, 104)
        later_cadence = make_features(series, uneven, 104)
        np.testing.assert_allclose(original_features.matrix[:104], later_cadence.matrix[:104])

    def test_residual_features_match_clock_time_across_missing_hours(self):
        hours = np.delete(np.arange(100), 16)
        features = make_features(hours.astype(float), hours * 3600, 40)
        # At 30h the previous day is 6h even with a missing sample at 16h.
        index = np.searchsorted(hours, 30)
        self.assertEqual(features.level[index], 26.5)
        self.assertEqual(features.aligned[index, 5], 6 - 26.5)
        self.assertTrue(np.isnan(features.aligned[np.searchsorted(hours, 40), 5]))

    def test_scores_complete_windows_and_collapses_consecutive_false_alerts(self):
        epochs = np.arange(12) * 60
        alerts = np.zeros(12, dtype=bool)
        alerts[[2, 3, 4, 6, 9, 10]] = True
        scores = evaluate_events(epochs, alerts, [(120, 180), (300, 420), (660, 720)], 3)
        self.assertEqual(
            scores, {"events": 1, "delays": [1.0], "false_events": 2, "nominal_points": 4}
        )
