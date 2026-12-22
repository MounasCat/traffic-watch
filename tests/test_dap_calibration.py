"""Check nested isolation, score direction, reference folds and browser exports."""

import unittest

import numpy as np
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits

from traffic_watch import dap_calibration as dap
from traffic_watch import dap_study as study
from traffic_watch import lean
from traffic_watch.signal_sources import PUBLIC, STUDIES, load


def sample():
    rng = np.random.default_rng(27)
    x = rng.normal(size=(52, study.N_FEATURES))
    x[:, lean.Feature.DNS_HOME_RANK] = np.log1p(rng.uniform(0.5, 30, size=len(x)))
    return x, rng.normal(size=len(x)) + 12


class DapCalibrationTest(unittest.TestCase):
    def test_anchor_saturates_and_missing_dns_is_distinct_from_low_rank(self):
        x = np.zeros((4, study.N_FEATURES))
        x[:, lean.Feature.GLOBAL_HEAT] = np.log(4)
        x[:, lean.Feature.DNS_HOME_RANK] = np.log1p([0.5, 1, 20, 1000])
        np.testing.assert_allclose(dap.anchor(x), np.log([2, 4, 80, 80]) / 2)

    def test_low_tail_scale_and_paired_residual_direction(self):
        self.assertEqual(dap.lower_scale(np.zeros(5)), 1)
        self.assertEqual(dap.lower_scale(np.array([-1, 0, 9])), 2)
        self.assertEqual(dap.lower_scale(np.array([2, 0, 1])), 2)
        self.assertEqual(dap.lower_scale(np.array([-4, 9])), 1.5)
        x, y = sample()
        with threadpool_limits(limits=1):
            fold = dap.Calibrated(x, y).folds[0]
        fold.scale = 1.5
        fold.residuals = np.array([6, -3, 0])
        scale, scores = fold.scores()
        np.testing.assert_array_equal(scores, [4, 3, 0])
        np.testing.assert_array_equal(scale * scores, [6, 4.5, 0])
        np.testing.assert_array_equal(fold.scores(symmetric=True)[1], [6, 3, 0])

    def test_calibration_labels_cannot_tune_their_own_fold(self):
        x, y = sample()
        with threadpool_limits(limits=1):
            original = dap.Calibrated(x, y)
            _, train, _ = original.baseline.folds[0]
            held = np.setdiff1d(np.arange(len(y)), train)
            y[held] -= 12
            changed = dap.Calibrated(x, y)
        a, b = original.folds[0], changed.folds[0]
        self.assertEqual(a.penalty, b.penalty)
        self.assertEqual(a.scale, b.scale)
        np.testing.assert_array_equal(a.coef, b.coef)
        np.testing.assert_allclose(b.residuals, a.residuals + 12)

    def test_held_out_truth_cannot_change_any_reported_prediction(self):
        x, y = sample()

        def run():
            return study.evaluate(x, y, KFold(2).split(x))

        with threadpool_limits(limits=1):
            before = run()
            y[0] -= 10
            after = run()
        for name, values in vars(before).items():
            np.testing.assert_array_equal(values[0], getattr(after, name)[0])
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            study.evaluate(x, y, [(np.arange(40), np.arange(39, 52))])

    def test_interval_penalty_charges_both_tails_and_exact_threshold_is_a_miss(self):
        truth = np.zeros(3)
        values = np.array([[np.log(1.8), 0.5, 1], [-1, -2, -0.25], [0, -1, 1]])
        stats = study.diagnostics(truth, values)
        self.assertEqual(stats["hits"], 1)
        self.assertEqual((stats["below"], stats["above"], stats["covered"]), (1, 1, 1))
        self.assertAlmostEqual(stats["intervalScore"], round((4.25 + 20 * 0.75) / 3, 5))

    def test_page_routes_and_outward_rounding_precede_visibility(self):
        values = np.log([[100, 11.1, 1100.1], [100, 80, 120], [100, 80, 120]])
        fallback = np.log([[110, 5, 120]] * 3)
        trial = study.Trial(
            values,
            values,
            values,
            fallback,
            np.array([True, False, False]),
            np.array([False, True, False]),
            np.ones(3),
        )
        # Raw ratio < 100, but outward rounding gives 1101 / 11 > 100.
        # Only the second row should show, using the global prediction.
        page = study.page(np.log([100, 190, 100]), values, trial)
        self.assertEqual((page["near"], page["fallback"], page["noRange"]), (1, 1, 1))
        self.assertEqual((page["visible"], page["visibleHits"]), (1, 1))

    def test_frozen_baseline_and_identical_fold_membership(self):
        current = load(study.RESULTS)
        old = load(STUDIES / "regional-results.json")
        for key in ("us", "transfer_fr"):
            for prior, row in zip(old["trials"][key], current["trials"][key], strict=True):
                self.assertEqual(prior["domain"], row["domain"])
                self.assertEqual(prior["actual"], row["actual"])
                self.assertEqual(prior["fold"], row["fold"])
                self.assertEqual(prior["near"], row["route"] == "regional")
                np.testing.assert_allclose(
                    [prior["estimate"], prior["low"], prior["high"]], row["baseline"]
                )

    def test_stress_groups_and_scores_recompute_from_published_rows(self):
        data = load(study.RESULTS)
        trials = data["trials"]
        us = {r["domain"] for r in trials["us"]}
        other = {s.domain for s in study.unmatched()}
        self.assertTrue(us.isdisjoint(other))
        self.assertEqual(other, {r["domain"] for r in trials["unmatched"]})
        self.assertTrue(us.isdisjoint(r["domain"] for r in trials["transfer_fr"]))
        self.assertEqual(us, {r["domain"] for r in trials["dns"]})
        ranks = load(PUBLIC / "regional.json")["rows"]
        for row in trials["dns"]:
            self.assertEqual(row["fold"], 2 if ranks.get(row["domain"], [0] * 9)[8] else 1)
        for key, rows in trials.items():
            y = np.log([r["actual"] for r in rows])
            expected = data["reports"]["42" if key == "us" else key]
            for model in ("baseline", "current"):
                values = np.log([r[model] for r in rows])
                self.assertTrue(np.all(values[:, 1] <= values[:, 0]))
                self.assertTrue(np.all(values[:, 0] <= values[:, 2]))
                self.assertEqual(study.diagnostics(y, values), expected[model])

    def test_browser_overlay_uses_exact_regional_folds(self):
        groups, raw = lean.snapshot()
        train = groups["us"]
        x = np.stack([raw(s.domain)[: study.N_FEATURES] for s in train])
        y = np.log([s.pv for s in train])
        packed = load(study.OVERLAY)
        baseline = load(PUBLIC / "regional-model.json")["models"]["us"]
        self.assertEqual(baseline["names"], [s.domain for s in train])
        self.assertEqual(packed["checks"], load(study.RESULTS)["checks"])
        self.assertEqual(packed["dnsCap"], dap.DNS_CAP)
        with threadpool_limits(limits=1):
            model = dap.Calibrated(x, y)
            for orig, old, new, fitted in zip(
                baseline["folds"], model.baseline.folds, packed["folds"], model.folds, strict=True
            ):
                self.assertEqual(orig["train"], old[1].tolist())
                np.testing.assert_allclose(orig["coef"], old[0].coef)
                np.testing.assert_allclose(new["coef"], fitted.coef)
                np.testing.assert_allclose(new["scores"], fitted.scores()[1])
                self.assertAlmostEqual(new["lowerScale"], fitted.scale)
                self.assertEqual(new["penalty"], fitted.penalty)
            expected = study.parity(model, raw)
        cases = load(study.FIXTURE)
        self.assertEqual(cases.keys(), expected.keys())
        for domain in cases:
            np.testing.assert_allclose(cases[domain], expected[domain])
