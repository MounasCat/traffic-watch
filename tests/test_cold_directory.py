"""The additional public breakdowns never supply independent validation sites."""

import unittest
from copy import deepcopy

from traffic_watch import cold_directory
from traffic_watch.cold_followup import pinned


class DirectoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = pinned("directory", cold_directory.DIGEST)
        cls.result = cold_directory.review(cls.data)
        cls.host = cls.data["relatedProperty"]
        cls.capture = pinned("lock-19", cls.data["batches"]["19"]["capture"])["sites"][cls.host]

    def run_report(self, report):
        checked = cold_directory.timestamp(self.data["firstReview"][self.host])
        return cold_directory.host_report(self.host, report, self.capture, checked)

    def test_repeats_are_excluded_from_first_decisions(self):
        self.assertEqual(self.result["hosts"], 8)
        self.assertEqual(self.result["estimates"], 6)
        self.assertEqual(self.result["filingHints"], 6)
        self.assertEqual(
            self.result["recovered"], {"underestimated.cn": 3814, "www.gnix807.cn": 926}
        )
        self.assertEqual(self.result["unblindedRetries"], ["www.gnix807.cn"])

    def test_two_sparse_reports_share_one_property(self):
        self.assertEqual(self.result["eligibleOwnerReports"], 0)
        self.assertEqual(self.result["publicProperty"], "congyu.de")
        self.assertEqual(
            self.result["breakdowns"],
            {
                "congyu.de": dict(
                    primary=947, recordedPV=12, observedDates=10, absentDates=20, factor=78.9167
                ),
                "zrblog.top": dict(
                    primary=652, recordedPV=33, observedDates=19, absentDates=11, factor=19.7576
                ),
            },
        )

    def test_counts_cannot_move_to_another_host_period_or_subset(self):
        for part, key, value in [
            ("monthly", "hostname", "zrblog.top"),
            ("monthly", "path", "/"),
            ("monthly", "endAt", "1796054400000"),
            ("daily", "hostname", "www.congyu.de"),
            ("daily", "timezone", "UTC"),
            ("daily", "unit", "hour"),
            ("daily", "startAt", "0"),
        ]:
            r = deepcopy(self.data["reports"][self.host])
            r[part]["query"][key] = value
            with self.subTest(part=part, key=key), self.assertRaises(ValueError):
                self.run_report(r)

    def test_daily_rows_are_checked_without_padding_or_coercion(self):
        for key, value in [
            ("2026-11-01", 0),
            ("2026-11-05", True),
            ("2026-11-05", 2),
            ("2026-11-05T00:00:00", 1),
            ("2026-10-31", 1),
            ("2026-11-31", 1),
        ]:
            r = deepcopy(self.data["reports"][self.host])
            r["days"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.run_report(r)
        for total in (11, 12.0, "12", {"value": 12}):
            r = dict(self.data["reports"][self.host], pageviews=total)
            with self.subTest(total=total), self.assertRaises(ValueError):
                self.run_report(r)

    def test_request_digests_and_timestamps(self):
        for key in ("at", "sha256"):
            r = deepcopy(self.data["reports"][self.host])
            r["daily"][key] = r["monthly"][key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.run_report(r)
        r = dict(self.data["reports"][self.host], homeSha256="0" * 64)
        with self.assertRaises(ValueError):
            self.run_report(r)
        with self.assertRaises(ValueError):
            cold_directory.timestamp("2026-12-28T00:32:47")

    def test_an_early_review_cannot_be_hidden(self):
        d = deepcopy(self.data)
        d["firstReview"]["loneapex.cn"] = d["batches"]["14"]["published"]
        with self.assertRaisesRegex(ValueError, "already reviewed"):
            cold_directory.review(d)
        d = deepcopy(self.data)
        d["firstReview"]["www.gnix807.cn"] = d["batches"]["17"]["published"]
        with self.assertRaisesRegex(ValueError, "retry history"):
            cold_directory.review(d)

    def test_related_host_cannot_be_relabelled_independent(self):
        d = deepcopy(self.data)
        d["relatedProperty"] = "zrblog.top"
        with self.assertRaisesRegex(ValueError, "Related host"):
            cold_directory.review(d)
        d = deepcopy(self.data)
        d["reports"]["zrblog.top"]["batch"] = "19"
        with self.assertRaisesRegex(ValueError, "detached"):
            cold_directory.review(d)
