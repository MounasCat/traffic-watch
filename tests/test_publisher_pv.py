"""Admittance and forecast tests for project-level traffic counters."""

import unittest
from datetime import date

from traffic_watch import fangtuo, sidebar_check, yifan
from traffic_watch.rate_history import forecast
from traffic_watch.signal_sources import load


class PublisherTests(unittest.TestCase):
    def test_utc_browser_counts_keep_the_metric_change_and_abstentions(self):
        series, results = yifan.build()
        self.assertEqual(series["months"], {"2026-09": 1373, "2026-10": 1035, "2026-11": 853})
        self.assertEqual(series["scope"], "cloudflare-rum-site")
        self.assertEqual(series["timeZone"], "UTC")
        self.assertTrue(series["approximate"])
        self.assertNotIn("2026-08", series["months"])
        for key in ["structure", "revised", "links"]:
            self.assertIsNone(results[key])
        self.assertEqual(results["prior"], {"estimate": 932, "factor": 1.0926, "hit": True})
        with self.assertRaisesRegex(ValueError, "Changed publisher file"):
            yifan.build(lambda *_: b"{}")

    def test_no_imputation_of_provisional_or_absent_days(self):
        sample = {
            f"2024-02-{day:02}": dict(counts={"one": 4, "two": 5}, final=True)
            for day in range(1, 30)
        }
        self.assertEqual(yifan.daily(sample, "2024-02"), [9] * 29)
        sample["2024-02-29"]["counts"] = {}
        self.assertEqual(yifan.daily(sample, "2024-02")[-1], 0)
        for changes in (
            dict(final=False),
            dict(final=1),
            *(dict(counts={"a": v}) for v in (False, None, -1, 0, 3.2)),
        ):
            invalid = sample | {"2024-02-29": sample["2024-02-29"] | changes}
            with self.assertRaises(ValueError):
                yifan.daily(invalid, "2024-02")
        del sample["2024-02-29"]
        with self.assertRaisesRegex(ValueError, "Missing"):
            yifan.daily(sample, "2024-02")

    def test_precommitted_inputs_and_untouched_abstention(self):
        series, methods = fangtuo.build()
        self.assertEqual(series["months"], {"2026-11": 227})
        self.assertEqual(series["scope"], "publisher-property")
        self.assertEqual([m["estimate"] for m in methods.values()], [8113, 8042, 187])
        self.assertEqual([k for k, v in methods.items() if v["hit"]], ["partial"])
        self.assertEqual(sidebar_check.study(), load(sidebar_check.OUTPUT))
        self.assertIsNone(load(sidebar_check.INPUT)["sites"]["devexp.cn"]["capacity"])

    def test_updated_day_is_included_in_the_partial_month(self):
        now = "2026-11-03 09:02"
        ref = dict(updatedAt=now, boundary="2026-11-01", partialDays=3)
        snaps = {date(2026, 11, i).isoformat(): {"pv": i} for i in range(1, 4)}
        data = dict(updatedAt=now, totals=dict(pv=10), days=snaps)
        self.assertEqual(fangtuo.at_open(data, ref), 4)
        for changes in [
            dict(partialDays=2),
            dict(updatedAt=now[:-1] + "3"),
            dict(boundary="2026-12-01"),
        ]:
            with self.assertRaises(ValueError):
                fangtuo.at_open(data, ref | changes)
        for value in (-1, True, 3.0, "3", None):
            with self.assertRaises(ValueError):
                fangtuo.at_open(data | dict(totals={"pv": value}), ref)
        del snaps["2026-11-03"]
        with self.assertRaises(ValueError):
            fangtuo.at_open(data, ref)
        self.assertEqual(fangtuo.counts(data, "2026-11", 3, allow_gap=True), [1, 2, None])
        with self.assertRaises(ValueError):
            fangtuo.build(lambda _: b"{}")

    def test_sidebar_counts_only_distinct_local_document_paths(self):
        home = b'<head><script src="//cdn.jsdelivr.net/npm/docsify@4"></script></head><script>window.$docsify = {\nloadSidebar: true,\n}</script>'
        raw = b"".join(f"- [Guide](/guide/{i}.md)\n".encode() for i in range(5))
        raw += b"- [External](https://other.net/one.md)\n- [Video](/test.html)\n"
        self.assertEqual(sidebar_check.navigation(home, raw + raw), (5, 1))
        for bad in [
            home.replace(b"true", b"false"),
            home.replace(b"@4", b"@5"),
            home.replace(b"loadSidebar", b"basePath"),
        ]:
            with self.assertRaises(ValueError):
                sidebar_check.navigation(bad, raw)

    def test_rate_forecasts_stop_at_gaps_and_drop_future_evidence(self):
        values = {"2023-11": 30, "2023-12": 31, "2024-01": 124, "2024-02": 99_999}
        self.assertEqual(forecast(values, "2024-02"), {"previous": 116, "blend": 58})
        self.assertEqual(
            forecast(values | {"2024-02": None}, "2024-02"), forecast(values, "2024-02")
        )
        self.assertIsNone(forecast(values | {"2023-12": 0}, "2024-02"))
        self.assertIsNone(forecast(values, "2024-01"))
        for bad in [True, "8", 3.0, -1]:
            with self.assertRaises(ValueError):
                forecast(values | {"2023-11": bad}, "2024-02")
