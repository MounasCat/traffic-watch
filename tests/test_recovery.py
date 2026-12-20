import unittest

import numpy as np
from threadpoolctl import threadpool_limits

from traffic_watch.reach_sources import INDEX
from traffic_watch.recovery import build, check_reports, evaluate, inputs, samples, state
from traffic_watch.recovery_sources import HISTORY, latest_origins
from traffic_watch.signal_sources import PUBLIC, ROOT, STUDIES, load


class RecoveryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = load(INDEX)["rows"]
        cls.out = build()

    def test_replay_and_frozen_experiments(self):
        # Different BLAS implementations can change SLSQP's last few digits.
        # Only fitted values have a numerical tolerance. Labels, splits, sources
        # and all reported metrics must still reproduce exactly.
        frozen = load(STUDIES / "recovery.json")
        self.assertEqual(self.out.keys(), frozen.keys())
        for key, experiment in self.out.items():
            if key not in ("fr", "us"):
                self.assertEqual(experiment, frozen[key])
                continue
            expected = frozen[key]
            self.assertEqual(experiment.keys(), expected.keys())
            self.assertEqual(experiment["summary"], expected["summary"])
            np.testing.assert_allclose(
                experiment["weights"], expected["weights"], rtol=0, atol=1e-8
            )
            for row, ref in zip(experiment["rows"], expected["rows"], strict=True):
                with self.subTest(domain=ref["domain"]):
                    self.assertEqual(row | {"methods": None}, ref | {"methods": None})
                    self.assertEqual(row["methods"].keys(), ref["methods"].keys())
                    for name, value in row["methods"].items():
                        # One thousandth of a page view per million, plus one
                        # rounding unit in the six-decimal stored predictions.
                        np.testing.assert_allclose(
                            value, ref["methods"][name], rtol=1e-9, atol=1e-6, err_msg=name
                        )
        for k, count in (("fr", 190), ("us", 383)):
            rows = self.out[k]["rows"]
            self.assertEqual(count, len(rows))
            self.assertEqual(count, len({r["domain"] for r in rows}))
            self.assertEqual({r["fold"] for r in rows}, set(range(5)))
            for weights in self.out[k]["weights"]:
                self.assertAlmostEqual(sum(weights), 1, places=6)
                self.assertGreaterEqual(min(weights), 0)
            for r in rows:
                self.assertEqual(r["state"], state(self.index[r["domain"]]))
        self.assertEqual(self.out["cn"]["summary"]["count"], 216)

    def test_held_out_label_cannot_change_its_prediction(self):
        data = samples(self.index)["fr"]
        item = next(r for r in self.out["fr"]["rows"] if r["state"] == "gap")
        h = item["domain"]

        def held_out_methods():
            rows = evaluate(data, self.index)["rows"]
            return next(r for r in rows if r["domain"] == h)["methods"]

        # Keep the isolation check exact, with identical BLAS threading in
        # both runs, just as in build().
        with threadpool_limits(limits=1):
            original = held_out_methods()
            data[h] = (data[h][0] * 100, data[h][1])
            self.assertEqual(held_out_methods(), original)
        old = self.index[h]
        np.testing.assert_array_equal(inputs(old), inputs(old[:10] + [100, 500]))

    def test_chrome_origin_dates_and_boundaries(self):
        archive = load(HISTORY)
        self.assertEqual(set(archive), {h for h, r in self.index.items() if state(r) == "gap"})
        for domain, (month, count, tier, host) in archive.items():
            self.assertTrue(host == domain or host.endswith("." + domain))
            self.assertGreaterEqual(count, 1)
            self.assertGreater(tier, 0)
            self.assertEqual(month, max(i for i, v in enumerate(self.index[domain][4:10], 6) if v))
        lines = [
            "https://example.org.evil.net,1000",
            "https://x.example.org,100000",
            "https://b.example.org,100000",
        ]
        self.assertEqual(
            latest_origins(lines, {"example.org"}),
            {"example.org": (2, 20, (100000, "b.example.org"))},
        )

    def test_disclosures_use_separate_period_and_matching_region(self):
        rows = load(PUBLIC / "cn-verification.json")
        self.assertEqual(len(rows), 9)
        self.assertEqual(len(rows), len(self.out["audit"]["rows"]))
        for bad in (
            {"year": 2024},
            {"site": "9999999900"},
            {"uv": 0},
            {"url": "https://example.org/"},
        ):
            with self.assertRaises(ValueError):
                check_reports([rows[0] | bad])
        with self.assertRaises(ValueError):
            check_reports(rows + rows[:1])

    def test_standalone_worker_fixtures_match_full_studies(self):
        for file, field in (
            ("precision-models.json", "calculator"),
            ("reach-results.json", "checks"),
        ):
            fixture = load(ROOT / "live/test/fixtures" / file)
            self.assertEqual(fixture[field], load(STUDIES / file)[field])
