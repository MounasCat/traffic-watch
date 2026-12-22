"""Independent monthly study, source boundaries and evidence-first lookups."""

import unittest
from copy import deepcopy

from traffic_watch.cn_external import (
    INPUT,
    ORIGINAL,
    OUTPUT,
    build,
    evaluate,
    gate,
    validate,
)
from traffic_watch.signal_sources import PUBLIC, load
from traffic_watch.sitemap_month import lookup, training


class IndependentStudyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load(INPUT)
        cls.original = load(ORIGINAL)["sites"]
        cls.result = build()

    def test_frozen_results_and_failures_are_reproducible(self):
        result = self.result
        self.assertEqual(result, load(OUTPUT))
        self.assertFalse(result["passed"])
        study = result["checks"]["external"]
        self.assertEqual(study["target"]["baseline"]["hits"], 2)
        self.assertEqual(study["target"]["estimate"]["hits"], 2)
        self.assertEqual(study["baseline"]["median"], 2.3089)
        self.assertEqual(study["estimate"]["median"], 2.4455)
        self.assertEqual(study["target"]["baseline"]["worst"], 123.3582)
        coverage = result["coverage"]
        self.assertEqual(
            (coverage["sites"], coverage["estimated"], coverage["inInterval"]), (12, 9, 7)
        )
        self.assertEqual(coverage["excluded"]["teek.seasir.top"], "missing")
        self.assertEqual(coverage["excluded"]["www.moecard.app"], "noMonth")
        self.assertGreater(result["checks"]["externalPrevious"]["count"], 10)

    def test_current_and_past_holdout_counts_are_never_inputs(self):
        pool = training(self.original, load(PUBLIC / "sparse-month.json")["hosts"], structured=True)
        self.assertEqual(len(pool), 10)
        changed = deepcopy(self.data["sites"])
        for s in changed.values():
            for r in s["months"].values():
                r["pageviews"] *= 1000
                for part in r["hosts"].values():
                    part["days"] = [v * 1000 for v in part["days"]]
                    part["visits"] = part["seconds"] = 1
        fresh = evaluate(changed, pool, set())
        for old, new in zip(
            self.result["cases"]["external"], fresh["cases"]["external"], strict=True
        ):
            self.assertEqual(old | {"actual": 1000 * old["actual"]}, new)
        ranked = evaluate(changed, pool, {"wutongyu.site"})
        self.assertEqual(ranked["coverage"]["excluded"]["www.wutongyu.site"], "rank")

    def test_every_counter_has_a_unique_unseen_tracker_and_valid_origin(self):
        validate(self.data, self.original)
        host = "lilith.xtower.site"
        for previous in (
            {"www." + host: dict(source={"www." + host: []}, tracker="x")},
            {
                "other.org": dict(
                    source={"other.org": []}, tracker=self.data["sites"][host]["tracker"]
                )
            },
        ):
            with self.assertRaisesRegex(ValueError, "overlaps"):
                validate(self.data, previous)
        for mutation in ("map", "source", "query", "count"):
            changed = deepcopy(self.data)
            site = changed["sites"][host]
            part = site["months"]["2026-11"]["hosts"][host]
            if mutation == "map":
                site["map"]["documents"][0]["url"] = "https://other.org/sitemap.xml"
            if mutation == "source":
                site["source"][host][-1]["url"] = "https://raw.githubusercontent.com/a/b/main/file"
            if mutation == "query":
                part["daily"]["url"] += "&path=%2F"
            if mutation == "count":
                part["days"][0] += 1
            with self.subTest(mutation), self.assertRaises(ValueError):
                validate(changed, self.original)

    def test_measured_lookup_needs_no_network_and_never_fills_an_incomplete_month(self):
        label, response = lookup("lilith.xtower.site", self.fail)
        self.assertIn("计数器", label)
        self.assertEqual(response["months"]["2026-11"], 34787)
        _, commercial = lookup("www.moecard.app", self.fail)
        self.assertIn("2026-10", commercial["months"])
        self.assertNotIn("2026-11", commercial["months"])

    def test_gate_requires_five_independent_sites_and_strict_threshold(self):
        rows = [dict(host=str(i), baseline=179, estimate=179, actual=100) for i in range(5)]
        self.assertTrue(gate(rows))
        self.assertFalse(gate(rows[:4]))
        self.assertFalse(gate(rows[:1] * 5))
        # Better median and P90 but one fewer strict hit at exactly 1.8.
        for r in rows:
            r["estimate"] = 100
        rows[0]["estimate"] = 180
        self.assertFalse(gate(rows))
