import hashlib
import unittest

import numpy as np

from traffic_watch.reach import Cross, cohorts, features, fit, verify
from traffic_watch.reach_sources import INDEX, chrome_rows, graph_subset
from traffic_watch.signal_sources import PUBLIC, STUDIES, load


class ReachTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = load(INDEX)["rows"]
        cls.output = load(STUDIES / "reach-results.json")
        cls.samples = cohorts(cls.index)

    def test_domain_features_do_not_merge_lookalikes_or_fill_missing(self):
        rows = chrome_rows(
            [
                "https://news.sample.org,5000",
                "http://sample.org,500000",
                "https://nosample.org,1000",
                "https://sample.org.com,5000",
            ],
            {"sample.org"},
        )
        self.assertEqual(rows, {"sample.org": [2, 202, 5000]})
        row = graph_subset(["33\t0\t21\t0\tcn.edu.suda\t6"], set(), {})
        self.assertEqual(row["suda.edu.cn"], [None, 33, 21, 6])
        with self.assertRaises(ValueError):
            features(self.index["suda.edu.cn"])

    def test_model_and_export_use_same_signals_and_folds(self):
        model = self.output["model"]
        self.assertEqual(model["digest"], hashlib.sha256(INDEX.read_bytes()).hexdigest())
        self.assertEqual(model, load(PUBLIC / "reach-model.json"))
        self.assertEqual(len(self.index), model["size"])
        known = set()
        for k, samples in self.samples.items():
            rows = self.output["report"][k]["records"]
            names = {s.domain for s in samples}
            self.assertEqual(names, {r["domain"] for r in rows})
            self.assertEqual(len(names), len(rows))
            self.assertFalse(names & known)
            known.update(names)
            omitted = []
            for fold in model["models"][k]["folds"]:
                missing = set(range(len(samples))) - set(fold["train"])
                self.assertEqual(len(missing), len(fold["errors"]))
                omitted.extend(missing)
            self.assertEqual(sorted(omitted), list(range(len(samples))))
            for r in rows:
                self.assertLessEqual(r["bounds"][0], r["methods"]["cv"])
                self.assertGreaterEqual(r["bounds"][1], r["methods"]["cv"])
        pro = self.output["report"]["professional"]["records"]
        self.assertEqual({r["sector"] for r in pro}, {"pro"})
        self.assertEqual(set(model["known"]), known)

    def test_unseen_label_mutation_cannot_change_or_narrow_its_prediction(self):
        samples = self.samples["fr"][:65]
        trained = fit(samples[:-1], self.index, 42)

        def estimate():
            result = verify(samples, [-1], trained, trained[1], self.index, 1)[0]
            return result["methods"], result["bounds"], result["near"]

        old = estimate()
        samples[-1].pv *= 42
        self.assertEqual(old, estimate())

    def test_cvplus_residuals_use_only_excluded_domains(self):
        x = np.random.default_rng(9).normal(size=(100, 10))
        y = np.arange(100, dtype=float)
        model = Cross(x, y, 7)
        for fitted, train, errors in model.folds:
            ids = np.setdiff1d(np.arange(len(x)), train)
            pred = fitted.predict(x[ids])[0]["blend"]
            np.testing.assert_allclose(abs(pred - y[ids]), errors)
