"""Cross-fold independence and parity with the two published scorecards."""

import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from threadpoolctl import threadpool_limits

from traffic_watch import lean, lean_study
from traffic_watch.lean_archive import load_rows
from traffic_watch.signal_sources import PUBLIC, load


class CompactTest(unittest.TestCase):
    def test_features_and_unseen_target(self):
        rng = np.random.default_rng(11)
        x = rng.normal(size=(65, 18)) * 4
        y = rng.normal(size=65)
        design = lean.design(x)
        np.testing.assert_array_equal(design[:, :10], x[:, lean.CORE])
        self.assertLessEqual(np.max(abs(design[:, 10:])), 3)
        with threadpool_limits(limits=1):
            t = lean.compare(x, y)
            y[2] += 30
            np.testing.assert_allclose(lean.compare(x, y)[2], t[2])
        self.assertTrue(np.all(t[:, 1] <= t[:, 0]))
        self.assertTrue(np.all(t[:, 0] <= t[:, 2]))
        self.assertFalse(np.any(t[:, 6] > t[:, 3]))
        self.assertFalse(np.any(t[:, 7] * t[:, 3]))

    def test_frozen_page_and_all_routes(self):
        data = load(lean_study.RESULTS)
        summary = load(PUBLIC / "lean-summary.json")
        self.assertEqual(
            summary,
            dict(
                **data["checks"],
                paired=data["panels"]["both"],
                sizes=lean_study.summarize_curve(data["curve"]),
            ),
        )
        rows = data["trials"]["month"]
        self.assertEqual(len({r["domain"] for r in rows}), 171)
        self.assertEqual(sum(r["displayed"] for r in rows), 161)
        self.assertEqual(sum(r["route"] == "global" for r in rows), 2)
        for r in rows:
            self.assertEqual(r["displayed"], r["page"] is not None)
            if r["route"] == "global":
                self.assertEqual(r["page"], r["oldPage"])
            if r["displayed"]:
                self.assertLessEqual(r["pageLow"], r["page"])
                self.assertLessEqual(r["page"], r["pageHigh"])
        for page, key in [(True, "lean"), (False, "lean_all")]:
            self.assertEqual(lean_study.report(rows, page), summary[key])
        self.assertEqual(lean_study.paired(rows), data["panels"])
        self.assertEqual(summary["paired"]["page"]["current"]["n"], 15)
        self.assertEqual(summary["paired"]["all"]["vendor"]["n"], 18)
        self.assertEqual(summary["lean_all"]["target"]["hits"], data["depth"]["direct"]["hits"])

    def test_replay_never_replaces_estimates_or_copies_vendor_measurements(self):
        data = load(lean_study.RESULTS)
        rows = data["trials"]["month"]
        archive = load_rows()
        self.assertEqual(lean_study.historical(rows, archive), data["history"])
        self.assertEqual(data["checks"]["lean_oct"]["count"], 38)
        for extra in [
            archive[0],
            dict(archive[0], month="2026-11"),
            dict(archive[0], domain="unknown"),
        ]:
            with self.assertRaises(ValueError):
                lean_study.historical(rows, archive + [extra])
        with TemporaryDirectory() as temp:
            dest = Path(temp) / "comparison.csv"
            lean_study.export(dest, rows, archive)
            with dest.open(encoding="utf-8-sig") as f:
                report = list(csv.DictReader(f))
        self.assertEqual(len(report), 805)
        fixed = {r["域名"]: r for r in report[:171]}
        for r in report[171:]:
            self.assertEqual(r["网页新版 PV"], fixed[r["域名"]]["网页新版 PV"])
            self.assertFalse(r["Semrush推算 PV"] or r["对照分组"])
            self.assertNotEqual(r["核对月"], "2026-11")

    def test_smaller_training_sets_keep_all_held_out_domains(self):
        data = load(lean_study.RESULTS)
        curve = data["curve"]
        self.assertEqual(curve["42"]["100"]["all"], data["checks"]["lean_all"])
        self.assertEqual(len(curve), 5)
        for split in curve.values():
            for fraction, trial in split.items():
                self.assertEqual(
                    trial["sizes"], [n * int(fraction) // 100 for n in (136, 137, 137, 137, 137)]
                )
                self.assertEqual(trial["all"]["count"], 171)
                self.assertEqual(trial["page"]["total"], 171)
        self.assertEqual(lean_study.summarize_curve(curve)[2]["current"], 144.6)

    def test_model_matches_artifact(self):
        sets, raw = lean.snapshot()
        sites = sets["fr"]
        x = np.stack([raw(s.domain) for s in sites])
        y = np.log([s.pv for s in sites])
        saved = load(PUBLIC / "lean-model.json")
        self.assertEqual(saved["names"], [s.domain for s in sites])
        self.assertEqual(saved["core"], lean.CORE)
        with threadpool_limits(limits=1):
            model = lean.Compact(x, y, 42)
        np.testing.assert_allclose(model.coef, saved["coef"], atol=1e-10)
        for (coef, errors), rule in zip(model.folds, saved["folds"], strict=True):
            np.testing.assert_allclose(coef, rule["coef"], atol=1e-10)
            np.testing.assert_allclose(errors, rule["errors"], atol=1e-10)
            self.assertNotIn("train", rule)
