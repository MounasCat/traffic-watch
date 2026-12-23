"""A single site's historical Baidu property must remain separate from the main test."""

import json
import unittest
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from traffic_watch import cuger_months as study
from traffic_watch.io import json_bytes
from traffic_watch.signal_sources import load


class CugerHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = study.build()
        cls.frozen = load(study.LOCK)["sites"][study.HOST]
        cls.months = {
            key: {"actual": row["actual"], "daily": row["daily"]}
            for key, row in cls.report["months"].items()
        }

    def test_replay_and_all_seven_complete_months(self):
        self.assertEqual(json_bytes(self.report), study.RESULTS.read_bytes())
        monthly = self.report["months"]
        self.assertEqual(list(monthly), [f"2023-{m:02d}" for m in range(5, 12)])
        self.assertEqual(sum(row["days"] for row in monthly.values()), 214)
        self.assertEqual(sum(row["actual"] for row in monthly.values()), 18830)
        self.assertEqual(
            [r["actual"] for r in monthly.values()], [2735, 2458, 2349, 4044, 3091, 2320, 1833]
        )
        self.assertEqual(
            [r["previous"] for r in monthly.values()], [None, 2647, 2540, 2349, 3914, 3194, 2245]
        )
        self.assertEqual(
            [r["v36"] for r in monthly.values()], [1439, 1393, 1439, 1439, 1393, 1439, 1393]
        )
        for row in monthly.values():
            self.assertEqual(row["days"], len(row["daily"]))
            self.assertEqual(row["actual"], sum(row["daily"]))
        checks = self.report["checks"]
        self.assertEqual([row["hits"] for row in checks["all"].values()], [7, 3, 4, 4, 5, 6])
        self.assertEqual(checks["all"]["v36"]["sites"], 1)
        self.assertEqual(checks["all"]["v36"]["hitRate"], 0.57143)
        self.assertEqual(checks["all"]["v36"]["median"], 1.7645)
        self.assertEqual(checks["all"]["previous"]["abstained"], 1)
        self.assertEqual(checks["paired"]["v36"]["eligible"], 6)
        self.assertEqual(checks["paired"]["v36"]["hitRate"], 0.66667)
        self.assertEqual(checks["paired"]["previous"]["hitRate"], 1.0)

    def test_missing_observations_and_partial_months_are_never_filled(self):
        trend = [
            ["2023/04/01 - 2023/04/30", 29],
            ["2023/05/01 - 2023/05/31", 31],
            ["2023/06/01 - 2023/06/11", 11],
        ]
        daily = [
            [f"2023/{m:02d}/{d:02d}", 1]
            for m, n in [(4, 30), (5, 31), (6, 11)]
            for d in range(1, n + 1)
        ]
        daily[0][1] = "--"
        expected = {"2023-05": {"actual": 31, "daily": [1] * 31}}
        self.assertEqual(study.reconcile(trend, daily), expected)
        self.assertEqual(study.reconcile(trend, daily[1:]), expected)
        self.assertEqual(study.reconcile(trend, daily[31:]), {})
        for observations, dates in [
            (trend * 2, daily),
            (trend, daily * 2),
            ([["2023/04/01 - 2023/05/01", 31]], daily),
        ]:
            with self.assertRaises(ValueError):
                study.reconcile(observations, dates)

    def test_mutations_to_one_or_both_series_are_detected(self):
        for mutation in ["count", "both", "missing", "bool", "swap", "month"]:
            series = deepcopy(self.months)
            month = series["2023-05"]
            if mutation == "count":
                month["actual"] += 1
            elif mutation == "both":
                month["daily"][0] += 1
                month["actual"] += 1
            elif mutation == "missing":
                month["daily"].pop(12)
            elif mutation == "bool":
                month["daily"][0] = True
            elif mutation == "swap":
                month["daily"].reverse()
            else:
                series.pop("2023-06")
            with self.subTest(mutation), self.assertRaises(ValueError):
                study.validate(series)

    def test_no_previous_across_gap_and_exact_threshold_is_a_miss(self):
        rows = study.observations(
            {k: v for k, v in self.months.items() if k != "2023-06"}, self.frozen
        )
        self.assertEqual(rows[1]["month"], "2023-07")
        self.assertIsNone(rows[1]["previous"])
        cases = [dict(rows[0], actual=y, v36=x) for x, y in [(9, 5), (5, 9), (8, 5)]]
        self.assertEqual(study.scores(cases)["v36"]["hits"], 1)

    def test_raw_chart_format_and_hash_are_checked(self):
        item = {
            "fields": ["simple_date_title", "pv_count"],
            "items": [[["2023/06/01"]], [[23]], []],
        }
        raw = json_bytes({"result": item})
        with (
            patch.object(Path, "is_file", return_value=True),
            patch.object(Path, "read_bytes", return_value=raw),
        ):
            with self.assertRaisesRegex(ValueError, "Changed Baidu chart"):
                study.chart(Path("cache"), "calendar")
            with patch.dict(study.CHARTS["calendar"], sha256=sha256(raw).hexdigest()):
                self.assertEqual(study.chart(Path("cache"), "calendar"), [["2023/06/01", 23]])
        for invalid in [
            dict(item, fields=["simple_date_title", "visitor_count"]),
            dict(item, items=[[["2023/06/01"]], []]),
            dict(item, items=[[["2023/06/01"]], [[23, 24]]]),
        ]:
            with self.assertRaises(ValueError):
                study.unpack(json.dumps({"result": invalid}))

    def test_predictions_checked_before_pv_and_originals_replayed_if_present(self):
        with patch.object(study, "LOCK") as lock, patch.object(study, "chart") as chart:
            lock.read_bytes.return_value = b"{}"
            with self.assertRaisesRegex(ValueError, "forecast lock"):
                study.build(Path("cache"))
            chart.assert_not_called()
        with (
            patch.object(Path, "is_dir", return_value=True),
            patch.object(study.transfer, "_from_pages", return_value={}) as pages,
        ):
            with self.assertRaisesRegex(ValueError, "structural predictions"):
                study.replay(Path("cache"))
            pages.assert_called_once_with({study.HOST: self.frozen}, Path("cache/docs"))
