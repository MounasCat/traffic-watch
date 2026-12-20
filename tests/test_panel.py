import json
import unittest
from datetime import timedelta
from pathlib import Path

import numpy as np

from traffic_watch import pv_ensemble as pv
from traffic_watch import wiki_forecast as wf
from traffic_watch import wiki_panel as panel

ROOT = Path(__file__).resolve().parents[1]


class PanelTests(unittest.TestCase):
    def test_collection_filters_hosts_and_keeps_zero_distinct_from_absence(self):
        host = "zh.wikipedia.org"
        sites = [
            {"url": "https://" + host},
            {"url": "https://ab.wikipedia.org", "closed": ""},
            {"url": "https://zh.wikipedia.org.example.com"},
        ]
        self.assertEqual(panel.projects({"sitematrix": {"1": {"site": sites}}}), [host])
        item = {
            "project": "zh.wikipedia",
            "access": "all-access",
            "agent": "user",
            "granularity": "daily",
            "timestamp": "2024010100",
            "views": 0,
        }
        self.assertEqual(panel.observations(host, {"items": [item]})[:2], [0, None])
        with self.assertRaises(ValueError):
            panel.observations(host, {"items": [item, item]})
        for bad in (
            {"agent": "all-agents"},
            {"project": "en.wikipedia"},
            {"views": -1},
            {"timestamp": "2027010100"},
            {"timestamp": "2024010101"},
        ):
            with self.assertRaises(ValueError):
                panel.observations(host, {"items": [item | bad]})

    def test_rolling_origins_have_disjoint_labels_and_language_groups(self):
        n = (panel.END - panel.START).days + 1
        train, cal, test = wf.split_windows(n)
        self.assertEqual(len(test), 11)
        self.assertEqual(test[-1] + wf.DAYS, n)
        self.assertTrue(np.all(np.diff(np.r_[train, cal, test]) == wf.DAYS))
        for lang in ("zh", "en", "fr", "es", "de", "ar"):
            self.assertEqual(
                wf.language_holdout(lang + ".wikipedia.org"),
                wf.language_holdout(lang + ".wikibooks.org"),
            )

    def test_forecasts_cannot_see_a_future_spike_and_gaps_are_not_zero_filled(self):
        history = np.full((3, 480), 50.0)
        first = wf.window(history, 420)
        history[1, 420:] = 1e8
        history[2, 400] = np.nan
        after = wf.window(history, 420)
        np.testing.assert_array_equal(after[0], [0, 1])
        for i in (1, 2, 3):
            np.testing.assert_array_equal(first[i][:2], after[i])
        self.assertNotEqual(first[-1][1], after[-1][1])
        self.assertEqual(first[3][0], 1500)

    def test_stored_results_match_panel_dates_and_verified_counts(self):
        path = ROOT / "live" / "src" / "data"
        stats = json.loads((path / "wiki-forecast.json").read_text())
        snapshot = json.loads((path / "wiki-month.json").read_text())
        meta, hosts, values = wf.load_panel(ROOT / "data" / "wiki")
        self.assertEqual(meta["panelSHA256"], snapshot["panelSHA256"])
        self.assertEqual(snapshot["panelSHA256"], stats["panelSHA256"])
        self.assertEqual(snapshot["start"], str(panel.END - timedelta(days=29)))
        self.assertEqual(len(snapshot["rows"]), stats["latest"]["projects"])
        for host, row in snapshot["rows"].items():
            np.testing.assert_array_equal(row["daily"], values[hosts.index(host), -30:])
            if "estimate" in row:
                self.assertLessEqual(row["lower"], row["estimate"])
                self.assertGreaterEqual(row["upper"], row["estimate"])


class RootTests(unittest.TestCase):
    def test_months_and_design_exclude_post_period_and_outcomes(self):
        self.assertEqual(pv.months_ending("202601"), ["202511", "202512", "202601"])
        self.assertEqual(pv.design([[12, 8, 4, 1, 6]]).shape, (1, 4))
        for invalid in ([12, 8, 4, 1, 3], [12, 8, 4, 1, 6, 500], [12, 0, 1, 1, 2]):
            with self.assertRaises(ValueError):
                pv.design([invalid])

    def test_changing_a_root_label_cannot_change_its_own_prediction(self):
        x = np.log1p(np.arange(1, 201, dtype=float).reshape(50, 4))
        y = np.sin(x[:, 0]) + 6
        before = pv.cross_fit(x, y)
        y[4] += 2
        self.assertAlmostEqual(before[4], pv.cross_fit(x, y)[4])


class DepthTests(unittest.TestCase):
    def test_sibling_hosts_are_excluded_from_depth_training(self):
        from traffic_watch.host_depth import holdout

        visits = np.arange(1, 101, dtype=float)
        groups = np.repeat(np.arange(20), 5)
        depth = visits / 100
        base, local = holdout(visits, depth, groups)
        depth[:5] += 10
        after_base, after_local = holdout(visits, depth, groups)
        np.testing.assert_allclose(base[:5], after_base[:5])
        np.testing.assert_allclose(local[:5], after_local[:5])

    def test_scaling_does_not_use_future_volume(self):
        class Corrector:
            def predict(self, features):
                return np.ones(len(features))

        prior = np.array([27.0, 10_000_000.0])
        result = wf.adaptive_log(Corrector(), np.zeros((2, 1)), prior)
        self.assertAlmostEqual(result[0], np.log1p(27))
        self.assertEqual(result[1], 1)
