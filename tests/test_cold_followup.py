"""Secondary public counts cannot enter the owner trial or the reference set."""

import unittest
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from traffic_watch import cold_followup as study


class FollowupTests(unittest.TestCase):
    def setUp(self):
        self.data = study.pinned("followup", study.MANIFEST)

    def test_all_attempts_are_preserved(self):
        self.assertEqual(
            study.review(),
            dict(
                publicLeads=16,
                estimates=13,
                homepageFilings=5,
                secondaryDaySum=175,
                zeroDays=8,
                eligible=0,
            ),
        )

    def test_no_missing_outcome_or_late_capture(self):
        info = self.data["batches"]["08"]
        with self.assertRaisesRegex(ValueError, "Missing screening"):
            study.replay_batch("08", dict(info, exclusions={}))
        with self.assertRaisesRegex(ValueError, "after publication"):
            study.replay_batch("08", dict(info, published="2026-12-01T00:00:00Z"))
        with patch.object(study, "MANIFEST", "0" * 64):
            with self.assertRaisesRegex(ValueError, "Changed follow-up"):
                study.review()

    def test_public_daily_source_must_use_exact_calendar(self):
        c = self.data["secondary"]
        daily = [dict(date=f"2026-11-{i:02}", pageViews=v) for i, v in enumerate(c["daily"], 1)]
        source = dict(
            hostname=c["host"],
            provider=c["provider"],
            updatedAt=c["publishedThrough"],
            startDate="2026-11-01",
            timeZone="Asia/Shanghai",
            daily=daily,
        )
        study.compare_source(source, c)
        for extra in [
            dict(hostname="www." + source["hostname"]),
            dict(timeZone="UTC"),
            dict(daily=daily[1:]),
            dict(daily=[daily[1], *daily[1:]]),
            dict(daily=[dict(daily[0], pageViews=10.0), *daily[1:]]),
            dict(daily=[dict(daily[0], pageViews=11), *daily[1:]]),
        ]:
            with self.subTest(fields=list(extra)), self.assertRaises(ValueError):
                study.compare_source(source | extra, c)

    def test_publications_preserve_ineligible_results(self):
        self.assertEqual(
            study.publications(),
            dict(
                publicLeads=4,
                estimates=4,
                homepageFilings=4,
                charts=2,
                targetMonthCharts=1,
                eligible=0,
            ),
        )

    def test_chart_year_and_series_are_not_interchangeable(self):
        chart = {"months": ["2026-10", "2026-11"], "november2026": {"value": 7}}
        source = {
            "yearMonthList": ["2026年10月", "2026年11月"],
            "visitCountByMonthList": [1, 7],
            "apiVisitByMonthList": [5, 6],
        }
        study.compare_chart(chart, source)
        # Date-only screening must be sufficient to exclude another year.
        study.compare_chart({"months": ["2025-11"]}, {"yearMonthList": ["2025年11月"]})
        for extra in [
            dict(yearMonthList=["2025年10月", "2025年11月"]),
            dict(yearMonthList=["2026年11月"] * 2),
            dict(visitCountByMonthList=[1]),
            dict(visitCountByMonthList=[5, 6]),
        ]:
            with self.subTest(fields=extra), self.assertRaises(ValueError):
                study.compare_chart(chart, source | extra)

    def test_publishers_require_later_snapshot(self):
        record = {"checked": "2026-12-01T01:00:00Z", "sha256": "f" * 64}
        instant = datetime.fromisoformat(record["checked"])
        with self.assertRaisesRegex(ValueError, "before"):
            study.verify_record(record, instant, None)
        with TemporaryDirectory() as name:
            path = Path(name)
            (path / record["sha256"]).write_bytes(b"replacement")
            with self.assertRaisesRegex(ValueError, "snapshot"):
                study.verify_record(record, instant - timedelta(days=1), path)
