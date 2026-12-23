"""The PGSTY retrospective is one related publisher and does not enter model selection."""

import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from traffic_watch import pgsty_months
from traffic_watch import pgsty_transfer as study
from traffic_watch.signal_sources import load


class PublisherTransfer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = study.build()
        cls.locked = load(study.LOCK)["sites"]

    def test_replay_matches_saved_report_and_keeps_abstentions(self):
        self.assertEqual(self.report, load(study.RESULTS))
        latest = {r["host"]: r for r in self.report["latest"]}
        self.assertEqual(len(latest), 16)
        self.assertEqual(latest.keys(), self.locked.keys())
        for host, row in latest.items():
            frozen = self.locked[host]
            self.assertEqual(row["month"], frozen["period"])
            self.assertEqual({k: row[k] for k in study.DESIGNS}, frozen["scaled"])
        self.assertEqual(
            self.report["abstentions"],
            {
                "ddia.vonng.com": "no-map-date-or-archive",
                "oink.pgsty.com": "no-map-date-or-archive",
                "doc.pgsty.com": "no-usable-homepage",
            },
        )
        self.assertEqual(self.report["zeros"], [])
        self.assertEqual(latest["tpme.vonng.com"]["v36"], 8383)
        self.assertEqual(latest["tpme.vonng.com"]["actual"], 154)
        self.assertIsNone(latest["exp.pgsty.com"]["previous"])
        self.assertEqual(latest["doc.pgsty.com"]["previous"], 1019)

    def test_coverage_is_separate_from_multiplicative_errors(self):
        primary = self.report["checks"]["latest"]
        for part, method, eligible, available, hits in [
            ("all", "v33", 16, 6, 1),
            ("all", "v36", 16, 13, 1),
            ("all", "previous", 16, 10, 9),
            ("singleStream", "v36", 12, 9, 1),
            ("multiStream", "v36", 4, 4, 0),
            ("filing", "v36", 2, 2, 0),
            ("filing", "previous", 2, 2, 2),
            ("paired", "v36", 8, 8, 0),
            ("paired", "previous", 8, 8, 7),
        ]:
            stats = primary[part][method]
            with self.subTest(part=part, method=method):
                self.assertEqual(stats["eligible"], eligible)
                self.assertEqual(stats["available"], available)
                self.assertEqual(stats["abstained"], eligible - available)
                self.assertEqual(stats["hits"], hits)
        self.assertEqual(primary["all"]["v36"]["median"], 2.9865)
        self.assertEqual(primary["all"]["v36"]["p90"], 12.0174)
        self.assertEqual(primary["all"]["v36"]["worst"], 54.4351)
        history = self.report["checks"]["allMonthsSensitivity"]["all"]
        self.assertEqual(history["v36"]["eligible"], 177)
        self.assertEqual(history["v36"]["count"], 152)
        self.assertEqual(history["v36"]["sites"], 13)
        self.assertEqual(history["previous"]["count"], 159)
        self.assertEqual(history["previous"]["hits"], 131)

    def test_exactly_adjacent_months_day_scaling_and_leap_year(self):
        host = "pigsty.cc"
        months = {
            "2023-12": {"days": 31, "pageviews": 3100},
            "2024-01": {"days": 31, "pageviews": 310},
            "2024-02": {"days": 29, "pageviews": 1},
            "2024-04": {"days": 30, "pageviews": 300},
        }
        locked = {host: dict(self.locked[host], period="2024-04", days=30)}
        rows = study.observations(locked, {host: {"streams": 1, "months": months}})
        self.assertEqual([r["previous"] for r in rows], [None, 3100, 290, None])
        self.assertEqual([r["v36"] for r in rows], [8383, 8383, 7843, 8113])
        self.assertEqual([r["month"] for r in rows if r["latest"]], ["2024-04"])

    def test_strict_boundary_and_zeros(self):
        rows = [
            dict(host=str(i), actual=y, v36=x)
            for i, (y, x) in enumerate([(5, 9), (9, 5), (5, 8), (0, 30), (1, 0), (4, None)])
        ]
        result = study.metrics(rows, "v36")
        self.assertEqual(result["eligible"], 6)
        self.assertEqual(result["available"], 5)
        self.assertEqual(result["count"], 3)
        self.assertEqual(result["hits"], 1)
        self.assertEqual(result["abstained"], 1)
        self.assertEqual(result["worst"], 1.8)
        with self.assertRaises(ValueError):
            study.metrics([dict(host="negative", actual=1, v36=-1)], "v36")

    def test_refuses_mixed_inventory_and_stale_period(self):
        for mutation in ("alias", "streams", "period", "days"):
            sites = deepcopy(pgsty_months.load_months())
            site = sites["pigsty.cc"]
            if mutation == "alias":
                sites["www.pigsty.cc"] = sites.pop("pigsty.cc")
            elif mutation == "streams":
                site["streams"] += 1
            elif mutation == "period":
                del site["months"]["2026-09"]
            else:
                site["months"]["2026-09"]["days"] = 29
            with self.subTest(mutation), self.assertRaises(ValueError):
                study.observations(self.locked, sites)

    def test_lock_is_checked_before_outcomes_and_cache_inputs_are_label_free(self):
        raw = study.LOCK.read_bytes()
        with (
            patch.object(study, "LOCK") as altered,
            patch.object(pgsty_months, "load_months") as totals,
        ):
            altered.read_bytes.return_value = raw + b" "
            with self.assertRaisesRegex(ValueError, "forecast lock"):
                study.build()
            totals.assert_not_called()
        cache = Path("local-originals")
        with patch.object(study, "freeze", return_value={"sites": {}}) as extractor:
            with self.assertRaisesRegex(ValueError, "homepage"):
                study.replay(cache)
            manifest, folder = extractor.call_args.args
            self.assertEqual(folder, cache)
            self.assertEqual(extractor.call_args.kwargs, {"revised": True, "links": True})
            self.assertEqual(len(manifest["sites"]), 15)
            self.assertNotIn("doc.pgsty.com", manifest["sites"])
            for host, row in manifest["sites"].items():
                self.assertEqual(set(row), {"source", "map"})
                self.assertEqual(list(row["source"]), [host])
                self.assertEqual(row["source"][host][0]["url"], f"https://{host}/")
