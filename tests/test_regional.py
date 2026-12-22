import hashlib
import unittest

import numpy as np

from traffic_watch.reach import Model, score
from traffic_watch.regional import COLUMNS, evaluate, vector, weights
from traffic_watch.regional_sources import COUNTERS, DIGEST, INDEX, REGIONAL, chrome, dns_rows
from traffic_watch.signal_sources import PUBLIC, STUDIES, load


class RegionalTest(unittest.TestCase):
    def test_origins_and_dns_require_exact_labels_and_distinguish_home(self):
        names = {"example.edu.cn"}
        lines = iter(
            [
                "origin,rank",
                "https://mail.example.edu.cn,1000",
                "https://example.edu.cn,100000",
                "http://www.example.edu.cn:8080,50000",
                "https://notexample.edu.cn,1000",
                "https://example.edu.cn.invalid,1000",
            ]
        )
        self.assertEqual(chrome(lines, names), {"example.edu.cn": [3, 1030, 1000, 30, 50000]})
        dns = [
            b"1,login.example.edu.cn",
            b"2,www.example.edu.cn",
            b"3,example.edu.cn",
            b"4,notexample.edu.cn",
        ]
        self.assertEqual(dns_rows(dns, names), {"example.edu.cn": [3, 2]})
        with self.assertRaises(ValueError):
            dns_rows(dns[1:], names)
        with self.assertRaises(ValueError):
            chrome(iter(["origin,rank", "https://example.edu.cn,42"]), names)

    def test_catalog_and_features_match_training(self):
        markets = load(REGIONAL)
        self.assertEqual(markets["markets"], list(DIGEST))
        model = load(PUBLIC / "regional-model.json")
        self.assertEqual(model["digest"], hashlib.sha256(REGIONAL.read_bytes()).hexdigest())
        index = load(INDEX)["rows"]
        schools = load(PUBLIC / "campus-tiers.json")
        self.assertEqual(len(schools), 361)
        for name, series in schools.items():
            self.assertTrue(name.endswith(".edu.cn"))
            self.assertEqual(len(series), 6)
            self.assertEqual(series[-1], markets["rows"].get(name, [0] * 11)[10] or None)
        for key, group in model["models"].items():
            self.assertEqual(group["columns"], COLUMNS[key])
            self.assertEqual(group["weights"], weights(key).tolist())
            self.assertTrue(set(group["names"]) <= set(model["known"]))
            x = np.stack(
                [vector(key, index[h], markets["rows"].get(h, [0] * 11)) for h in group["names"]]
            )
            np.testing.assert_allclose(x.mean(axis=0), group["center"])
            for fold in group["folds"]:
                self.assertEqual(len(fold["train"]) + len(fold["errors"]), len(x))

    def test_holdout_label_cannot_affect_its_score_or_interval(self):
        rng = np.random.default_rng(26)
        x = rng.normal(size=(60, 14))
        y = rng.normal(size=60)
        before = evaluate(x, y, weights("fr"), anchor=10)
        y[0] += 100
        np.testing.assert_array_equal(before[0], evaluate(x, y, weights("fr"), anchor=10)[0])

    def test_tied_neighbors_do_not_depend_on_counter_order(self):
        x = np.zeros((60, 3))
        y = np.arange(len(x), dtype=float)
        for values in (y, y[::-1]):
            model = Model(x, values, np.ones(3))
            self.assertAlmostEqual(model.predict(x[:1])[0]["blend"][0], np.median(y))

    def test_results_cover_the_same_sites_and_keep_counter_totals_separate(self):
        output = load(STUDIES / "regional-results.json")
        self.assertEqual(output["checks"], load(PUBLIC / "regional-summary.json"))
        self.assertEqual(output["checks"]["absent"]["count"], 19)
        counters = {
            r["host"]: sum(d[1] for d in r["days"])
            for r in load(STUDIES / "counter-days.json")["rows"]
            if all(r["days"])
        }
        self.assertEqual(counters, {r["domain"]: r["actual"] for r in output["trials"]["cz"]})
        self.assertTrue(counters.keys() <= load(COUNTERS).keys())
        for key, rows in output["trials"].items():
            self.assertEqual(len(rows), len({r["domain"] for r in rows}))
            stats = output["checks"][key]
            for pred, col in [("baseline", "baseline"), ("estimate", "current")]:
                errors = np.abs(np.log([r[pred] / r["actual"] for r in rows]))
                self.assertEqual(score(errors), stats[col])
            self.assertEqual(stats["count"], len(rows))
            self.assertTrue(all(0 < r["low"] <= r["estimate"] <= r["high"] for r in rows))
