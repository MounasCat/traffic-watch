"""Calendar, scope and evaluation boundaries of the V33 counter backfill."""

import hashlib
import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from traffic_watch.cn_history import (
    INPUT,
    OUTPUT,
    RESULTS,
    build,
    metrics,
    registry,
    replay,
    validate,
)
from traffic_watch.signal_sources import PUBLIC, load
from traffic_watch.sitemap_month import lookup


class CounterHistoryTest(unittest.TestCase):
    def setUp(self):
        self.data = load(INPUT)
        self.sites = registry()

    def test_rebuilds_all_observations_and_never_overwrites_a_month(self):
        published, trials = build()
        self.assertEqual(published, load(OUTPUT))
        self.assertEqual(trials, load(RESULTS))
        rows = published["rows"]
        self.assertEqual((len(rows), len({r["host"] for r in rows})), (45, 15))
        self.assertEqual(sum(len(r["days"]) for r in self.data["observations"]), 1367)
        for row in rows:
            host = row["host"]
            self.assertEqual(row["hosts"], [host])
            self.assertNotIn(row["period"], self.sites[host]["months"])
            _, result = lookup(host, self.fail)
            self.assertEqual(result["source"], row["url"])
            self.assertEqual(result["months"][row["period"]], row["monthlyPv"])
        _, result = lookup("noneback.github.io", self.fail)
        self.assertEqual(result["months"]["2026-01"], 221)
        self.assertNotIn("2026-02", result["months"])
        self.assertEqual(result["months"]["2026-03"], 231)

    def test_rejects_mismatched_or_partial_evidence(self):
        row = self.data["observations"][0]
        for change in [
            {"month": min(self.sites[row["host"]]["months"])},
            {"host": "pengs.top"},
            {"host": "www." + row["host"]},
            {"days": row["days"][:-1]},
            {"pageviews": row["pageviews"] + 1},
            {"pageviews": float(row["pageviews"])},
            {"stats": {**row["stats"], "url": row["stats"]["url"] + "&path=/blog"}},
            {"daily": {**row["daily"], "sha256": "0"}},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate(dict(self.data, observations=[row | change]), self.sites)
        with self.assertRaises(ValueError):
            validate(dict(self.data, observations=[row, row]), self.sites)
        with self.assertRaises(ValueError):
            validate(dict(self.data, timezone="UTC"), self.sites)

    def test_cached_response_must_reproduce_values_as_well_as_hashes(self):
        row = deepcopy(self.data["observations"][0])
        data = dict(self.data, observations=[row])
        stats = {k: row[k] for k in ("pageviews", "visits")}
        stats["totaltime"] = row["seconds"]
        daily = {
            "pageviews": [
                {"x": f"{row['month']}-{i:02d}", "y": v} for i, v in enumerate(row["days"], 1)
            ]
        }
        with TemporaryDirectory() as directory:
            cache = Path(directory)
            for key, content in [("daily", daily), ("stats", stats)]:
                raw = json.dumps(content).encode()
                digest = hashlib.sha256(raw).hexdigest()
                (cache / digest).write_bytes(raw)
                row[key]["sha256"] = digest
            validate(data, self.sites, cache)
            row["visits"] += 1
            with self.assertRaisesRegex(ValueError, "disagree"):
                validate(data, self.sites, cache)
            (cache / row["stats"]["sha256"]).write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Changed counter"):
                validate(data, self.sites, cache)

    def test_frozen_external_predictions_and_consecutive_months_are_separate(self):
        additions = validate(self.data, self.sites)
        result = replay(self.sites, additions)
        checks = result["checks"]
        self.assertEqual(checks["external"]["count"], 18)
        self.assertEqual(checks["external"]["sites"], 6)
        self.assertEqual(checks["external"]["hits"], 8)
        self.assertEqual(checks["development"]["count"], 6)
        self.assertEqual(sum(map(len, result["excluded"].values())), 21)
        self.assertEqual(checks["previous"]["count"], 38)
        self.assertEqual(checks["previous"]["sites"], 14)
        self.assertFalse(
            any(
                r["host"] == "noneback.github.io" and r["month"] == "2026-03"
                for r in result["previous"]
            )
        )
        original = load(PUBLIC / "cn-external.json")["cases"]["external"]
        baselines = {r["host"]: r["baseline"] for r in original}
        for r in result["frozen"]:
            if r["cohort"] == "external":
                self.assertEqual(r["estimate"], baselines[r["host"]])
        target = additions["blog.storia.ren"]["2026-03"]
        target["pageviews"] *= 10
        changed = replay(self.sites, additions)
        self.assertEqual(
            [r["estimate"] for r in result["frozen"]], [r["estimate"] for r in changed["frozen"]]
        )

        def predicted(results):
            return next(
                (r["baseline"], r["estimate"])
                for r in results["previous"]
                if r["host"] == "blog.storia.ren" and r["month"] == "2026-03"
            )

        self.assertEqual(predicted(result), predicted(changed))

    def test_cutoff_is_strict_on_either_side(self):
        rows = [
            dict(host=str(a), estimate=a, actual=b, low=1, high=200)
            for a, b in [(180, 100), (100, 180), (179, 100)]
        ]
        self.assertEqual(metrics(rows)["hits"], 1)
