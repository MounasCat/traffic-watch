import unittest

import numpy as np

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
        self.assertEqual(self.out, load(STUDIES / "recovery.json"))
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
        data[h] = (data[h][0] * 100, data[h][1])
        altered = evaluate(data, self.index)
        self.assertEqual(
            next(r for r in altered["rows"] if r["domain"] == h)["methods"], item["methods"]
        )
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
