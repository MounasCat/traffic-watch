"""Guard the V32 study against scope drift and holdout leakage."""

import unittest
from hashlib import sha256

import numpy as np
from threadpoolctl import threadpool_limits

from traffic_watch import lean, lean_study, market, market_dns, market_study
from traffic_watch.lean import TrialColumn
from traffic_watch.regional_sources import REGIONAL
from traffic_watch.signal_sources import PUBLIC, load


class MarketTests(unittest.TestCase):
    def test_new_features_are_bounded_and_use_the_homepage_peak(self):
        groups, raw = market.snapshot()
        data = load(REGIONAL)
        columns = data["fields"]
        self.assertEqual(columns[-1], "homePeak")
        for row in data["rows"].values():
            self.assertEqual(len(row), len(columns))
            self.assertTrue(0 <= row[-1] <= min(row[2], row[5]))
        hosts = [s.domain for s in groups["fr"]]
        x = np.stack([raw(domain) for domain in hosts])
        matrix = market.MarketModel.design(x)
        self.assertTrue(np.all(np.abs(matrix[:, -3:]) <= 3))
        np.testing.assert_allclose(matrix[:, :-3], lean.design(x[:, :-1]))
        self.assertTrue(any(data["rows"][h][5] != data["rows"][h][-1] for h in hosts))
        for row, name in zip(matrix, hosts, strict=True):
            total, peak = (data["rows"][name][i] for i in (2, -1))
            self.assertAlmostEqual(row[-1], max(-3, np.log1p(total - peak) - np.log1p(total)))
        with self.assertRaises(ValueError):
            market.MarketModel.design(x[:, :-1])

    def test_held_out_labels_cannot_change_predictions_or_intervals(self):
        rng = np.random.default_rng(20)
        x = rng.normal(size=(60, len(lean.Feature) + 1))
        y = rng.normal(size=len(x))
        with threadpool_limits(limits=1):
            before = market.compare(x, y)
            fold = before[:, TrialColumn.FOLD] == 1
            self.assertTrue(before[fold, TrialColumn.UPDATED].any())
            y[fold] += 20
            after = market.compare(x, y)
        np.testing.assert_array_equal(before[fold], after[fold])

    def test_fitted_coefficients_residuals_and_geometry(self):
        sets, raw = market.snapshot()
        sites = sets["fr"]
        x = np.stack([raw(s.domain) for s in sites])
        y = np.log([s.pv for s in sites])
        with threadpool_limits(limits=1):
            model, examples = market.export_model(x, y, sites, raw)
        market_study.check(model, load(market_study.MODEL))
        market_study.check(examples, load(market_study.FIXTURE))
        self.assertEqual(model["digest"], sha256(REGIONAL.read_bytes()).hexdigest())
        previous = load(PUBLIC / "lean-model.json")
        for key in ("center", "scale", "density", "precision", "limit", "weights"):
            np.testing.assert_allclose(previous[key], model[key])
        self.assertEqual(len(model["coef"]), len(previous["coef"]) + 3)
        self.assertEqual(sum(len(row["errors"]) for row in model["folds"]), len(sites))

    def test_dns_ablation_rejects_changed_dates_or_baseline(self):
        saved = load(market_study.RESULTS)["dns"]
        self.assertEqual(saved["dates"], list(market_dns.DATES))
        groups, raw = lean.snapshot()
        sites = groups["fr"]
        ranks = saved["ranks"]
        x = np.stack([raw(s.domain) for s in sites])
        y = np.log([s.pv for s in sites])
        with threadpool_limits(limits=1):
            self.assertEqual(saved, market_dns.evaluate(sites, x, y, ranks))
        name = sites[0].domain
        for replacement in ([None], [1] * 8, [-1] * 8):
            with self.assertRaises(ValueError):
                market_dns.evaluate(sites, x, y, ranks | {name: replacement})

    def test_summary_and_matched_domain_replay(self):
        saved = load(market_study.RESULTS)
        rows = saved["trials"]["month"]
        prior = market_study.reference(rows)
        self.assertEqual(len(set(prior)), 171)
        for page, key in [(True, "lean"), (False, "lean_all")]:
            self.assertEqual(lean_study.report(rows, page), saved["checks"][key])
        self.assertEqual(saved["checks"]["lean"]["target"]["baseline"], 138)
        self.assertEqual(saved["checks"]["lean"]["target"]["hits"], 142)
        self.assertEqual(saved["checks"]["lean_transfer"]["target"]["hits"], 90)
        self.assertEqual(saved["verified"]["count"], 142)
        panels = lean_study.paired(rows, original=prior)
        self.assertEqual(panels, saved["panels"])
        self.assertEqual(
            load(market_study.SUMMARY),
            dict(
                **saved["checks"],
                sizes=lean_study.summarize_curve(saved["curve"]),
                paired=panels["both"],
            ),
        )
        with self.assertRaises(ValueError):
            market_study.reference([dict(rows[0], fold=99), *rows[1:]])
