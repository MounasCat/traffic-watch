import unittest
from urllib.parse import urlsplit

from traffic_watch.cn_common import root
from traffic_watch.precision_cases import portals
from traffic_watch.signal_sources import PUBLIC, STUDIES, load
from traffic_watch.transfer import build, held_out, learn, order, split


class TransferTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.study = build()
        cls.task = portals(load(STUDIES / "precision-inputs.json"))

    def test_reproduce_matched_cohort_and_separate_naturally_sparse_groups(self):
        import json

        self.assertEqual(json.loads(json.dumps(self.study)), load(PUBLIC / "transfer.json"))
        self.assertEqual({m["n"] for m in self.study["methods"].values()}, {77})
        self.assertEqual([self.study["sparse"][k]["base"]["n"] for k in [1, 2]], [3, 5])
        self.assertEqual(self.study["withoutLargest"]["base"]["n"], 30)
        self.assertEqual(self.study["paired"]["regions"], 7)
        for row in self.study["sites"].values():
            url = urlsplit(row["url"])
            self.assertIn(url.scheme, ["http", "https"])
            self.assertTrue(url.hostname.endswith(".gov.cn"))

    def test_no_target_used_as_reference_and_prefix_order_ignores_values(self):
        rows = self.task.rows
        targets = set()
        donors = set()
        for r, ps in split(rows):
            targets.add(root(r))
            keys = [root(p) for p in ps]
            self.assertEqual(keys, sorted(set(keys), key=order))
            self.assertTrue(
                all(p["site"][:4] == r["site"][:4] and p["site"] != r["site"] for p in ps)
            )
            donors.update(keys)
        self.assertFalse(targets & donors)

        def membership(rows):
            return {root(r): [root(p) for p in ps] for r, ps in split(rows)}

        self.assertEqual(
            membership(rows), membership([dict(r, pv=i + 1) for i, r in enumerate(reversed(rows))])
        )

    def test_learned_weights_ignore_outer_predictions_and_held_out_truth(self):
        rows = self.task.rows
        tr, te = next(
            (tr, te) for tr, te in self.task.folds if rows[te[0]]["site"].startswith("53")
        )
        train, test = [rows[i] for i in tr], [rows[i] for i in te]
        poisoned = [dict(r, base=0, eligible=False) for r in train]
        for size, (weights, n) in learn(poisoned).items():
            self.assertGreater(n, 0)
            self.assertAlmostEqual(sum(weights), 1)
            self.assertTrue(all(0 <= w <= 1 for w in weights))
            self.assertEqual(
                weights.round(6).tolist(), self.study["fits"]["53"][size - 1]["weights"]
            )
        for r in held_out(train, [dict(r, pv=1) for r in test]):
            self.assertEqual(r["base"], next(k["base"] for k in test if k["host"] == r["host"]))
