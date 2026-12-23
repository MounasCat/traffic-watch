"""Keep small-site models, launch safeguards and sample boundaries reproducible."""

import tempfile
import unittest
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from math import expm1
from pathlib import Path

from traffic_watch.signal_sources import STUDIES, load
from traffic_watch.small_lock import freeze
from traffic_watch.small_site import design
from traffic_watch.small_v36 import RESULTS, estimator, features, panel, predict, replay


class SmallV36Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.homes, cls.sites, cls.pool = panel()

    def test_thin_navigation_and_flat_paths(self):
        host = "blog.xuzhuo.xyz"
        home, doc = self.homes[host], self.sites[host]["map"]
        before = deepcopy(doc)
        self.assertTrue(design(home, doc)[0])
        self.assertFalse(features(home, doc)[0])
        self.assertAlmostEqual(expm1(features(home, doc)[1][1]), 2)
        self.assertEqual(doc, before)
        other = "imsuk.cn"
        site = self.sites[other]["map"]
        self.assertEqual(site["directories"], 1)
        self.assertGreater(features(self.homes[other], site)[1][1], 1)

    def test_no_target_leakage_in_caution_or_interval(self):
        host = "ichunyu.github.io"
        home, doc = self.homes[host], self.sites[host]["map"]
        expected = predict(host, home, doc, self.pool)
        edited = self.pool.copy()
        edited[host] = replace(edited[host], features=[0] * 5, response=10**9, actual=10**8)
        self.assertEqual(predict("www." + host, home, doc, edited), expected)
        models = {False: estimator(self.pool, False)}
        with self.assertRaises(ValueError):
            predict(host, home, doc, self.pool, models=models)
        self.assertEqual(predict(host, home, None, self.pool)["caution"], "no-map")

    def test_published_dev_replay(self):
        out = replay()
        self.assertEqual(load(RESULTS), out)
        for key, n, hits in [
            ("november", 31, 21),
            ("earlier", 167, 91),
            ("sameFoldV34", 31, 17),
            ("firstReused", 7, 6),
            ("singleHost", 29, 20),
            ("flagged", 9, 5),
        ]:
            check = out["checks"][key]
            self.assertEqual((check["count"], check["hits"]), (n, hits))
        self.assertEqual(len({r["host"] for r in out["november"]}), 31)
        self.assertNotIn("seasir.top", self.pool)

    def test_single_page_reference_is_flagged(self):
        path = STUDIES / "playlist-lock.json"
        self.assertEqual(
            sha256(path.read_bytes()).hexdigest(),
            "b3499b5f469c0b2287a0ea9012276e69c9f3a0771ab3424039231b8ec3613071",
        )
        [(host, ref)] = load(path)["sites"].items()
        self.assertEqual(ref["sourceKind"], "github-pages-source-template")
        row = predict(host, ref["home"], ref["map"], self.pool)
        self.assertEqual(ref["v36"], row)
        self.assertEqual(row["caution"], "extrapolation")

    def test_freeze_refuses_overlap_labels_and_mixed_sources(self):
        host = "new.example"
        raw = b'<html><body><a href="/archives/">Archive</a></body></html>'
        key = sha256(raw).hexdigest()
        source = {host: [{"url": "https://" + host + "/", "sha256": key}]}
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            (cache / key).write_bytes(raw)
            out = freeze(dict(sites={host: dict(source=source)}), cache)
            self.assertEqual(out["sites"][host]["v36"]["caution"], "no-map")
            for extra in (
                dict(months={}),
                dict(pageviews=42),
                dict(sourceKind="raw"),
                dict(tracker=self.sites["imsuk.cn"]["tracker"]),
            ):
                with self.assertRaises(ValueError):
                    freeze(dict(sites={host: dict(source=source, **extra)}), cache)
            with self.assertRaises(ValueError):
                freeze(dict(sites={"www.imsuk.cn": {}}), cache)
            (cache / key).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                freeze(dict(sites={host: dict(source=source)}), cache)
