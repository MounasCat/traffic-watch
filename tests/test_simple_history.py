"""A dashboard can outlive its website. Test data validity and reporting scope."""

import unittest
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from traffic_watch import simple_history as history
from traffic_watch.io import json_bytes
from traffic_watch.signal_sources import load


class ChartTest(unittest.TestCase):
    def setUp(self):
        self.source = load(history.SOURCE)

    def test_published_aggregate_and_historical_observations(self):
        results = history.study()
        self.assertEqual(history.RESULTS.read_bytes(), json_bytes(results))
        self.assertEqual(results["archiveMonths"], 62)
        self.assertEqual(results["recordedPV"], 10246)
        self.assertEqual(len(results["emptyMonths"]), 20)
        self.assertEqual(len(results["rows"]), 42)
        self.assertEqual(results["scores"]["positiveEveryDay"]["weekday"]["eligible"], 9)
        self.assertIn("2026-11", results["emptyMonths"])
        self.assertTrue(all(r["actual"] > 0 for r in results["rows"]))
        self.assertIsNone(results["rows"][0]["weekday"])
        self.assertEqual(history.HOST, results["rows"][0]["host"])

    def test_whole_property_and_shanghai_boundaries(self):
        for key, value in (("host", "elsewhere.example"), ("timezone", "UTC"), ("owner", None)):
            with self.assertRaises(ValueError):
                history.months(self.source | {key: value})
        receipt = self.source["periods"][0]
        for field, value in (
            ("start", "2021-10-01T00:00:00Z"),
            ("end", "2023-12-31T16:00:00Z"),
            ("sha256", "changed"),
            ("pageviews", float(receipt["pageviews"])),
            ("url", receipt["url"] + "&path=/news"),
        ):
            with self.assertRaises(ValueError):
                history.bucket_series(receipt | {field: value}, *history.RANGES[0])
        buckets = receipt["buckets"]
        without_last = {k: v for k, v in buckets.items() if k != "2024-01-01"}
        self.assertEqual(
            history.bucket_series(receipt | {"buckets": without_last}, *history.RANGES[0]),
            without_last,
        )
        for changes in (
            {"2024-01-01": 4},
            {"2022-01-19": True},
            {"2022-01-19": -1},
            {"2021-10-05": 999},
        ):
            with self.assertRaises(ValueError):
                history.bucket_series(receipt | {"buckets": buckets | changes}, *history.RANGES[0])

    def test_daily_and_monthly_series_must_agree_by_month(self):
        altered = deepcopy(self.source)
        values = altered["periods"][-1]["buckets"]
        values["2021-10-01"] -= 1
        values["2021-11-01"] += 1
        with self.assertRaisesRegex(ValueError, "monthly reports"):
            history.months(altered)
        del altered["periods"][1]["buckets"]["2024-02-29"]
        with self.assertRaises(ValueError):
            history.months(altered)

    def test_recheck_with_a_local_receipt_and_ignore_non_pv_metrics(self):
        receipt = self.source["periods"][1]
        data = {
            "ok": True,
            "hostname": history.HOST,
            "timezone": history.TZ.key,
            "histogram": [
                {"date": d, "pageviews": v, "visitors": 7} for d, v in receipt["buckets"].items()
            ],
            **{k: receipt[k] for k in ("start", "end", "pageviews")},
        }
        with TemporaryDirectory() as folder:
            cache = Path(folder)
            body = json_bytes(data)
            digest = sha256(body).hexdigest()
            file = cache / digest
            file.write_bytes(body)
            sample = receipt | {"sha256": digest}
            counts = history.bucket_series(sample, *history.RANGES[1], cache=cache)
            self.assertEqual(sum(counts.values()), 6897)
            file.write_bytes(body + b" ")
            with self.assertRaisesRegex(ValueError, "Changed source"):
                history.bucket_series(sample, *history.RANGES[1], cache=cache)

    def test_no_backfill_across_empty_months(self):
        self.assertEqual(history.projections([], 30), history.projections([0] * 31, 30))
        self.assertIsNone(history.projections([0] * 31, 31)["weekday"])
        self.assertEqual(history.projections([5] * 29, 31)["weekday"], 155)
        self.assertEqual(history.projections([2] * 31, 28)["rate"], 56)
        self.assertIsNone(history.projections([2] * 20 + [0] * 11, 30)["extended"])
