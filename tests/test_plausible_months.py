"""Public Plausible checks need neither a login, network nor publisher originals."""

import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from traffic_watch import plausible_months as study
from traffic_watch.io import json_bytes
from traffic_watch.signal_sources import load

HOST = "xuanwo.io"


def chart(first, last, unit, values):
    """Shape of a pageview-only dashboard response in the fixed UTC+8 study."""
    start, end, labels = study.calendar_labels(first, last, unit)
    return dict(
        query=dict(
            site_id=HOST,
            metrics=["pageviews"],
            date_range=[f"{start}T00:00:00+08:00", f"{end}T23:59:59+08:00"],
            filters=[],
            dimensions=[f"time:{unit}"] if labels else [],
            include={},
        ),
        meta=dict(
            time_labels=labels,
            partial_time_labels=[],
            imports_included=False,
            time_label_result_indices=list(range(len(labels))),
        ),
        results=[
            dict(metrics=[v], dimensions=[labels[i]] if labels else [])
            for i, v in enumerate(values)
        ],
    )


class PublicPlausible(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = study.build()
        cls.source = study.SITES[HOST]
        cls.site = cls.report["sites"][HOST]
        cls.months = cls.site["months"]

    def test_two_frozen_predictions_and_history_are_separate(self):
        self.assertEqual(study.OUTPUT.read_bytes(), json_bytes(self.report))
        self.assertEqual(self.report["targetMonth"], "2026-11")
        self.assertEqual(
            self.site["forecast"],
            dict(
                host=HOST,
                month="2026-11",
                actual=2227,
                v33=None,
                v34=372,
                v36=350,
                capacity=394,
                links=517,
                weekday=1733,
            ),
        )
        self.assertEqual(len(self.months), 12)
        self.assertEqual(sum(m["days"] for m in self.months.values()), 365)
        self.assertEqual(sum(m["pageviews"] for m in self.months.values()), 72633)
        self.assertEqual(self.months["2026-10"]["pageviews"], 1783)
        self.assertEqual(self.months["2026-03"]["pageviews"], 32801)
        current = self.report["checks"]["target"]
        self.assertEqual(current["v36"]["median"], 6.3629)
        self.assertEqual(current["weekday"]["median"], 1.2851)
        self.assertEqual(current["v33"]["abstained"], 1)
        old = self.report["checks"]["history"]
        self.assertEqual(old["v36"]["count"], 11)
        self.assertEqual(old["v36"]["sites"], 1)
        self.assertEqual(old["previous"]["count"], 10)
        self.assertEqual(old["previous"]["hits"], 6)
        self.assertNotIn("weekday", old)

    def test_exact_effective_query_and_real_calendar(self):
        first = last = "2024-02"
        data = chart(first, last, "day", [3] * 29)
        self.assertEqual(study.unpack(data, HOST, first, last, "day"), [3] * 29)
        for key, value in [
            ("site_id", "www.xuanwo.io"),
            ("metrics", ["visitors"]),
            ("filters", [["is", "event:name", ["pageview"]]]),
            ("dimensions", ["time:month"]),
            ("include", {"imports": True}),
            ("include", {"compare": "previous_period"}),
            ("date_range", ["2024-02-01T00:00:00Z", "2024-02-29T23:59:59Z"]),
        ]:
            altered = deepcopy(data)
            altered["query"][key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                study.unpack(altered, HOST, first, last, "day")
        for key, value in [
            ("partial_time_labels", ["2024-02-29"]),
            ("time_labels", []),
            ("time_label_result_indices", [0] * 29),
            ("imports_included", True),
        ]:
            altered = deepcopy(data)
            altered["meta"][key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                study.unpack(altered, HOST, first, last, "day")
        data["results"][2] = data["results"][0]
        with self.assertRaises(ValueError):
            study.unpack(data, HOST, first, last, "day")

    def test_totals_need_native_integer_pageviews(self):
        for value in [False, -1, 17.5, "20", None]:
            data = chart("2026-11", "2026-11", "total", [value])
            with self.subTest(value=value), self.assertRaises(ValueError):
                study.unpack(data, HOST, "2026-11", "2026-11", "total")
        data = chart("2026-11", "2026-11", "total", [5, 12])
        with self.assertRaises(ValueError):
            study.unpack(data, HOST, "2026-11", "2026-11", "total")

    def test_six_chart_responses_must_agree(self):
        responses = self.source["responses"]
        bodies = {}

        def put(key, first, last, unit, counts):
            bodies[responses[key]["sha256"]] = json_bytes(chart(first, last, unit, counts))

        put(
            "yearDays",
            study.START,
            study.TARGET,
            "day",
            [v for month in self.months.values() for v in month["daily"]],
        )
        put(
            "yearMonths",
            study.START,
            study.TARGET,
            "month",
            [month["pageviews"] for month in self.months.values()],
        )
        for month, name in [("2026-10", "october"), ("2026-11", "november")]:
            put(name + "Days", month, month, "day", self.months[month]["daily"])
            put(name + "Total", month, month, "total", [self.months[month]["pageviews"]])
        with patch.object(study, "checked", side_effect=lambda path, digest: bodies[digest]):
            self.assertEqual(study.from_cache(HOST, self.source, Path(".")), self.months)
            put("novemberTotal", study.TARGET, study.TARGET, "total", [2228])
            with self.assertRaisesRegex(ValueError, "disagree"):
                study.from_cache(HOST, self.source, Path("."))

    def test_no_revised_labels_or_shifted_days(self):
        earlier = self.months[study.PRIOR]["daily"]
        for kind in ("swap", "first", "missing", "prior", "sum"):
            altered = deepcopy(self.months)
            if kind == "swap":
                altered[study.TARGET]["daily"].reverse()
            elif kind == "first":
                del altered[study.START]
            elif kind == "missing":
                altered["2026-02"]["daily"].pop()
            elif kind == "prior":
                altered[study.PRIOR]["daily"].reverse()
            else:
                altered[study.TARGET]["pageviews"] += 1
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                study.validate(altered, self.source, earlier)

    def test_public_dashboard_binding(self):
        source = self.source
        receipt = dict(
            source=source["publisher"],
            url=source["source"],
            at=source["dashboardAt"],
            sha256=source["dashboardSha256"],
            js=source["script"],
            jsSha256=source["scriptSha256"],
            meta={
                "domain": HOST,
                "offset": "28800",
                "native-stats-begin": source["nativeStatsBegin"],
                "logged-in": "false",
                "current-user-role": "public",
                "is-consolidated-view": "false",
                "limited-to-segment-id": "null",
            },
        )
        study.check_dashboard(HOST, source, receipt)
        for key, value in [
            ("domain", "other.example"),
            ("offset", "0"),
            ("logged-in", "true"),
            ("current-user-role", "owner"),
            ("limited-to-segment-id", "123"),
            ("is-consolidated-view", "true"),
        ]:
            changed = deepcopy(receipt)
            changed["meta"][key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                study.check_dashboard(HOST, source, changed)

    def test_bad_lock_or_wrong_prior_stops_before_loading_target(self):
        structure = load(study.STUDIES / self.source["locks"]["structure"]["file"])
        with (
            patch.object(Path, "read_bytes", return_value=b"{}"),
            patch.object(study, "load") as months,
        ):
            with self.assertRaisesRegex(ValueError, "forecast lock"):
                study.build()
            months.assert_not_called()
        with (
            patch.object(study.transfer, "_from_features", return_value=structure["sites"]),
            patch.object(study, "project", return_value=2227),
            patch.object(study, "load") as months,
        ):
            with self.assertRaisesRegex(ValueError, "weekday projection"):
                study.build()
            months.assert_not_called()
