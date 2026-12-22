import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from traffic_watch.cn_common import level, root
from traffic_watch.peer_calibration import adjust, trial, unique_peers
from traffic_watch.precision_cases import tasks
from traffic_watch.precision_models import main as train_models
from traffic_watch.precision_models import predict
from traffic_watch.precision_sources import graph_scale, parse_feed
from traffic_watch.signal_sources import PUBLIC, STUDIES, load


class CounterTests(unittest.TestCase):
    @staticmethod
    def feed(text, day="16.12. 2026", repeat=1):
        url = "https://www.toplist.cz/stat/42/"
        item = (
            f"<item><link>{url}</link><title>{day}</title><description>{text}</description></item>"
        )
        return f"<rss><channel><link>{url}</link>{item * repeat}</channel></rss>".encode()

    def test_sparse_days_and_counter_identity(self):
        data = self.feed("návštěvy: 22 zhlédnutí: 120 pořadí: 10 pořadí v kategorii: 2")
        self.assertEqual(parse_feed(data, "42"), [None] * 4 + [[22, 120]])
        with self.assertRaises(ValueError):
            parse_feed(data, "43")
        for invalid in [
            self.feed("návštěvy: 20 zhlédnutí: 9"),
            self.feed("hidden"),
            self.feed("návštěvy: 2 zhlédnutí: 9", repeat=2),
            self.feed("návštěvy: 2 zhlédnutí: 9", "17.12. 2026"),
        ]:
            with self.assertRaises(ValueError):
                parse_feed(invalid, "42")

    def test_descendants_stop_at_label_boundaries(self):
        graph = {
            "a.foo.gov.cn": {"harmonic": 8, "pageRank": 7},
            "foo.gov.cn": {"harmonic": 4, "pageRank": 19},
            "notfoo.gov.cn": {"harmonic": 1, "pageRank": 1},
        }
        self.assertEqual(graph_scale(graph, {"foo.gov.cn"}), {"foo.gov.cn": [2, 4, 7]})


class BenchmarkTests(unittest.TestCase):
    def test_unverified_checkpoint_rejected_before_training(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "model.ckpt"
            path.write_bytes(b"invalid")
            with patch("sys.argv", ["precision_models", str(path)]):
                with self.assertRaisesRegex(ValueError, "Unverified model checkpoint"):
                    train_models()

    @classmethod
    def setUpClass(cls):
        cls.cn, cls.fr, cls.cz = tasks()
        cls.scores = load(STUDIES / "precision-results.json")

    def test_pinned_crossfit_and_complete_predictions(self):
        cache = load(STUDIES / "precision-models.json")
        for task in (self.cn, self.fr, self.cz):
            self.assertEqual(task.fingerprint(), cache[task.name]["inputs"])
            seen = []
            for tr, te in task.folds:
                self.assertFalse(set(tr) & set(te))
                seen += te.tolist()
                if task.name == "cn":
                    for key in (root, lambda r: r["site"][:2]):
                        self.assertFalse(
                            {key(task.rows[i]) for i in tr} & {key(task.rows[i]) for i in te}
                        )
                if task.name == "fr":
                    self.assertEqual(len(tr), 102)
            self.assertEqual(sorted(seen), list(range(len(task.rows))))
            for values in cache[task.name]["predictions"].values():
                self.assertEqual(len(values), len(task.rows))
        first = self.fr.folds[0]
        self.fr.folds[0] = (first[0], np.append(first[1], first[0][0]))
        try:
            with self.assertRaises(ValueError):
                predict(self.fr, None)
        finally:
            self.fr.folds[0] = first

    def test_temporal_shift_and_root_holdout(self):
        records = {r["code"]: r for r in load(STUDIES / "counter-days.json")["rows"]}
        self.assertEqual(len(self.cz.rows), 640)
        for i, row in enumerate(self.cz.rows):
            pv = [r[1] for r in records[row["series_id"]]["days"]]
            self.assertEqual(row["pv"], pv[-1])
            self.assertAlmostEqual(self.cz.target[i], np.log(pv[3] / pv[2]))
            np.testing.assert_allclose(self.cz.train_x[i, :3], np.log(pv[:3][::-1]))
            np.testing.assert_allclose(self.cz.test_x[i, :3], np.log(pv[1:4][::-1]))

    def test_strict_reference_and_evaluation_sets_are_disjoint(self):
        records = trial(self.cn.rows, strict=True)
        self.assertEqual(records, self.scores["fixed"]["rows"])
        lookup = {r["series_id"]: r for r in self.cn.rows}
        support = {root(lookup[k]) for trial_row in records for k in trial_row["peers"]}
        self.assertFalse(support & {root(lookup[r["series_id"]]) for r in records})
        self.assertEqual(len(records), 77)
        for item in records:
            target = lookup[item["series_id"]]
            refs = [lookup[key] for key in item["peers"]]
            self.assertEqual(len(set(map(root, refs))), 3)
            self.assertTrue(
                all(level(r["site"]) == 2 and r["site"][:4] == item["site"][:4] for r in refs)
            )
            self.assertEqual(unique_peers(target, refs + [target]), refs)
            self.assertEqual(adjust(item["base"], refs)["blend"], item["blend"])
        with self.assertRaises(ValueError):
            adjust(100, [])

    def test_coverage_and_method_metrics_are_paired(self):
        for name, n in [("cn", 216), ("fr", 171), ("cz", 640), ("near", 146), ("fixed", 77)]:
            stats = self.scores[name]
            self.assertEqual(len(stats["rows"]), n)
            for method, result in stats["methods"].items():
                ratios = np.array([r[method] / r["pv"] for r in stats["rows"]])
                self.assertTrue(np.all(ratios > 0))
                self.assertEqual(result["n"], n)
                self.assertAlmostEqual(
                    np.exp(np.median(abs(np.log(ratios)))), result["median"], places=3
                )
                self.assertAlmostEqual(
                    np.mean((ratios >= 0.5) & (ratios <= 2)), result["within2"], places=4
                )

    def test_supplement_does_not_relabel_existing_hosts(self):
        original = load(PUBLIC / "domestic.json")
        extra = load(PUBLIC / "portal-extension.json")
        self.assertFalse(original["catalog"].keys() & extra["catalog"].keys())
        self.assertFalse(original["forecasts"].keys() & extra["forecasts"].keys())
        self.assertEqual(
            Counter(f["group"] for f in extra["forecasts"].values()), {"city": 12, "county": 371}
        )
