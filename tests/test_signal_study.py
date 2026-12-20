"""Regression checks for feature isolation and historical joins."""

import io
import unittest
from copy import deepcopy
from hashlib import sha256
from unittest.mock import patch

import numpy as np

from traffic_watch import signal_sources as src
from traffic_watch import signal_study as study


class FieldTests(unittest.TestCase):
    def test_verified_rank_prefix_and_exact_scope(self):
        raw = b"#harmonicc_pos\theader\n1\t0\t5\t0\tcn.gov.suzhou\n2\t0\t3\t0\tgov.suzhou\n"
        with patch.dict(src.SOURCES, cn=("", 2, sha256(raw).hexdigest())):
            data = src.graph(
                src.prefix(io.BytesIO(raw), "cn"), {"suzhou.gov.cn", "suzhou.gov"}, hosts=True
            )
            self.assertEqual(data, {"suzhou.gov.cn": {"harmonic": 1, "pageRank": 5}})
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                list(src.prefix(io.BytesIO(raw[:-24]), "cn"))
            with self.assertRaisesRegex(ValueError, "Changed"):
                list(src.prefix(io.BytesIO(raw.replace(b"5", b"6")), "cn"))
        cn = [{"host": "www.suzhou.gov.cn"}, {"host": "edu.suzhou.gov.cn"}]
        output = src.assemble(cn, {"rows": {}}, data, {}, {}, {})
        self.assertTrue(output["cn"][cn[0]["host"]])
        self.assertEqual(output["cn"][cn[1]["host"]], {})

    def test_map_dedup_and_exclusion(self):
        valid = dict(
            initial_base_domain="abc.gov",
            base_domain="abc.gov",
            source_list='["pulse","dap2"]',
            live="true",
            redirect="false",
            filter="false",
            sitemap_xml_scan_status="completed",
            sitemap_xml_detected="true",
            sitemap_xml_status_code="200",
            sitemap_xml_url="https://abc.gov/map.xml",
            sitemap_xml_count="576",
            sitemap_xml_page_hash="hash",
            scan_date="2026-11-27",
            pageviews=4100,
            visits=600,
        )
        rows = [
            valid,
            dict(valid, pageviews=1, visits=9999, sitemap_xml_url="https://a.abc.gov/map.xml"),
        ]
        for changes in [
            dict(source_list='["dap2"]'),
            dict(sitemap_xml_url="https://fakeabc.gov/map.xml"),
            dict(redirect="true"),
            dict(base_domain="other.gov"),
            dict(sitemap_xml_count="0"),
        ]:
            rows.append(dict(valid, sitemap_xml_page_hash="different", **changes))
        self.assertEqual(src.sitemaps(rows, {"abc.gov"}), {"abc.gov": {"entries": 576, "maps": 1}})

    def test_unique_topic_and_external_clicks(self):
        def topic(h):
            return ["Q1", "https://" + h + "/"]

        mapping = {
            "a.gov": {"Shared": topic("a.gov")},
            "b.gov": {"Shared": topic("b.gov")},
            "c.gov": {"Two": topic("c.gov"), "Three": topic("c.gov")},
            "d.gov": {"Four": topic("d.gov")},
            "e.gov": {"Five": topic("e.gov")},
        }
        topics = src.unique_topics(mapping, set(mapping))
        self.assertEqual(set(topics), {"Four", "Five"})
        rows = [
            b"Four\tFive\tlink\t150",
            b"other-external\tFive\texternal\t40",
            b"other-search\tFour\texternal\t75",
        ]
        self.assertEqual(
            src.search_referrals(rows, topics),
            {"d.gov": {"search": 75, "title": "Four", "item": "Q1"}},
        )
        mapping["e.gov"]["Five"] = topic("wrong.gov")
        with self.assertRaises(ValueError):
            src.unique_topics(mapping, set(mapping))


class ModelTests(unittest.TestCase):
    def test_temporal_splits(self):
        from traffic_watch.signal_temporal import time_splits, transitions

        archive = src.load(src.ROOT / "data/china/reports.json")
        pairs = transitions(archive)
        out = src.load(src.STUDIES / "temporal.json")
        web = src.load(src.PUBLIC / "signal-temporal.json")
        for year, n in [(2023, 209), (2024, 289), (2025, 307)]:
            seen = set()
            for train, test in time_splits(pairs, year):
                self.assertTrue(all(pairs[i][1]["year"] < year for i in train))
                for key in (study.root, lambda r: r["site"][:2]):
                    self.assertFalse(
                        {key(pairs[i][1]) for i in train} & {key(pairs[i][1]) for i in test}
                    )
                for i in test:
                    previous, current = pairs[i]
                    self.assertEqual(previous["year"], year - 1)
                    self.assertEqual(current["year"], year)
                    self.assertNotIn(i, seen)
                    seen.add(i)
                    row = out[str(year)]["rows"][current["host"]]
                    self.assertEqual(row["lastPV"], previous["pv"])
                    self.assertEqual(row["priorPosts"], previous["posts"])
            self.assertEqual(len(seen), n)
            self.assertEqual(web[str(year)]["methods"], out[str(year)]["methods"])

    def test_no_overlap(self):
        cn, _ = src.populations()
        folds = list(study.regions(cn))
        self.assertEqual(len(folds), 16)
        self.assertEqual(sorted(np.concatenate([test for _, test in folds])), list(range(len(cn))))
        for train, test in folds:
            for key in (lambda r: r["site"][:2], study.root):
                self.assertFalse({key(cn[i]) for i in train} & {key(cn[i]) for i in test})

    def test_held_out_target_and_unused_fields_do_not_affect_fit(self):
        x = np.arange(1, 91, dtype=float).reshape(-1, 3)
        x[0, 1] = np.nan
        train, test = np.arange(25), np.arange(25, 30)
        y = np.sin(np.arange(30))
        a = study.fit_split(x, y, train, test, True)
        y[test] = 1e9
        b = study.fit_split(x, y, train, test, True)
        np.testing.assert_array_equal(a, b)
        features = src.load(src.STUDIES / "features.json")["us"]
        data = list(features.values())[:30]
        bad = deepcopy(data)
        for r in bad:
            r.update(pv=9999, uv=123, visits=888)
        for (_, a), (_, b) in zip(study.variants(x, data), study.variants(x, bad), strict=True):
            np.testing.assert_equal(a, b)

    def test_prior_publication_join(self):
        cn, _ = src.populations()
        archive = src.load(src.ROOT / "data/china/reports.json")
        prior = study.previous_posts(cn, archive)
        self.assertEqual(sum(r is not None for r in prior), 307)
        self.assertEqual(prior, study.previous_posts(cn, [r for r in archive if r["year"] == 2024]))
        for r in cn:
            r["host"] = "changed." + r["host"]
        self.assertFalse(any(study.previous_posts(cn, archive)))

    def test_snapshot_consistency(self):
        data = src.load(src.STUDIES / "features.json")
        results = src.load(src.STUDIES / "predictions.json")
        web = src.load(src.PUBLIC / "signal-study.json")
        self.assertEqual(web, study.browser_data(results, data))
        self.assertEqual(sum("harmonic" in v for v in data["cn"].values()), 411)
        self.assertEqual(sum("search" in v for v in data["us"].values()), 193)
        self.assertEqual(sum("entries" in v for v in data["us"].values()), 108)
        original = src.load(src.PUBLIC / "pv-holdouts.json")["rows"]
        self.assertEqual(
            {d: v["estimates"]["base"] for d, v in results["matched"]["rows"].items()},
            {d: v[2] for d, v in original.items()},
        )
        for cohort in ("us", "matched"):
            for h, r in results[cohort]["rows"].items():
                p = r["estimates"]
                self.assertEqual(
                    p["fallback"], p["search" if "search" in data["us"][h] else "base"]
                )
            self.assertEqual(len(results[cohort]["repeats"]), 5)
        self.assertEqual(results["cn"]["rows"]["www.suzhou.gov.cn"]["pv"], 19519093)
        self.assertNotIn("www.suda.edu.cn", web["features"])
