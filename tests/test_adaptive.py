import json
import unittest
from datetime import date
from pathlib import Path

import numpy as np

from traffic_watch.adaptive import WINDOWS, examples, fit_group, victories


class HorizonTests(unittest.TestCase):
    def test_targets_do_not_change_history_or_posterior(self):
        values = np.random.default_rng(12).integers(1, 5000, size=(1, 300)).astype(float)
        for h, w in WINDOWS.items():
            before = examples(values, h)
            altered = values.copy()
            altered[:, -h:] = 1e7
            after = examples(altered, h)
            self.assertNotEqual(after["total"][-1], before["total"][-1])
            for key in ["logs", "group", "votes"]:
                np.testing.assert_allclose(before[key], after[key], atol=1e-9)
            np.testing.assert_allclose(after["votes"].sum(axis=1), w)
            altered[:, -h - 1] = np.nan
            self.assertNotIn(values.shape[1] - h, examples(altered, h)["t"])

    def test_test_labels_cannot_fit_choose_or_calibrate(self):
        sample = examples(np.random.default_rng(13).poisson(5, size=(1, 300)), 1)
        idx = np.arange(len(sample["total"]))
        masks = dict(
            fit=idx < 60, select=(idx >= 60) & (idx < 100), calibrate=(idx >= 100) & (idx < 150)
        )
        cfg, scores, _ = fit_group(sample, masks)
        sample["total"][150:] = 0
        new, s2, _ = fit_group(sample, masks)
        self.assertEqual(cfg, new)
        self.assertEqual(scores, s2)
        self.assertAlmostEqual(sum(cfg["weights"]), 1)
        np.testing.assert_array_equal(
            victories(np.array([[1, 1, 4]]), np.array([2])), [[0.5, 0.5, 0]]
        )

    def test_frozen_panel_and_nonoverlapping_dates(self):
        result = json.loads(Path("data/studies/horizons.json").read_text())
        panel = json.loads(Path("data/wiki/sources.json").read_text())
        self.assertEqual(result["model"]["panelSHA256"], panel["panelSHA256"])
        self.assertEqual(
            result["model"], json.loads(Path("live/src/data/horizons.json").read_text())
        )
        for h, run in result["results"].items():
            summary = result["model"]["horizons"][h]
            self.assertEqual(sum(row["rows"] for row in run["series"]), summary["rows"])
            end = "2025-12-31"
            for row in run["series"]:
                self.assertGreater(row["start"], end)
                end = row["end"]
                self.assertEqual(
                    (date.fromisoformat(end) - date.fromisoformat(row["start"])).days + 1, int(h)
                )
            for group, params in zip(run["groups"], summary["groups"], strict=True):
                loss = group["validationLoss"]
                self.assertEqual(min(loss, key=loss.get), params["choice"])
        self.assertLessEqual(
            result["results"]["30"]["matched"]["rows"], result["model"]["horizons"]["30"]["rows"]
        )
