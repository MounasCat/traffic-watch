"""A missing date is neither zero nor a completed observation."""

import json
import unittest
from urllib.parse import parse_qs, urlsplit

from traffic_watch.cn_months import period, verify_raw
from traffic_watch.partial_prior import forecast, parse, project
from traffic_watch.previous_month import project as full_project
from traffic_watch.public_month import measure

ERRORS = {f"test{i}.example": 2.0 for i in range(12)}


def counters(series):
    return {"pageviews": {"value": sum(series.values())}}, {
        "pageviews": [{"x": f"2026-10-{i:02}T00:00:00Z", "y": v} for i, v in sorted(series.items())]
    }


class PartialTest(unittest.TestCase):
    def test_no_fill_and_no_upgrade_to_complete(self):
        values = {i: 10 for i in range(1, 32)}
        values.pop(23)
        stats, daily = counters(values)
        self.assertNotIn(23, parse(stats, daily))
        report = forecast("site.example", stats, daily, "public", errors=ERRORS)
        self.assertEqual(report["estimate"], 300)
        self.assertNotIn("pageviews", report)
        self.assertNotIn("priorPv", report)
        self.assertEqual(report["reportedDays"], 30)
        self.assertGreater(report["high"], 600)
        with self.assertRaises(ValueError):
            verify_raw("2026-10", stats, daily)
        values[23] = 0
        with self.assertRaises(ValueError):
            verify_raw("2026-10", *counters(values))
        self.assertLess(project(values), report["estimate"])
        self.assertEqual(
            project(values), full_project([values.get(k, 0) + 1 for k in range(1, 32)]) - 30
        )

    def test_sparse_date_mismatch_and_duplicate_rejected(self):
        base = {d: 15 + d for d in range(1, 32)}
        self.assertEqual(project(base), full_project(list(base.values())))
        with self.assertRaisesRegex(ValueError, "complete month"):
            parse(*counters(base))
        del base[7]
        stats, daily = counters(base)
        with self.assertRaises(ValueError):
            parse({"pageviews": sum(base.values()) + 1}, daily)
        with self.assertRaises(ValueError):
            parse({"pageviews": float(sum(base.values()))}, daily)
        for row in (
            daily["pageviews"][0],
            {"x": "2026-11-01", "y": 0},
            {"x": "2026-10-07", "y": False},
            {"x": "2026-10-07", "y": -1},
        ):
            with self.assertRaises(ValueError):
                parse(stats, {"pageviews": daily["pageviews"] + [row]})
        for subset in (
            {k: 1 for k in range(1, 25)},
            {k: 1 for k in range(19, 32)},
            {k: 1 for k in range(4, 32) if k % 7},
        ):
            with self.assertRaises(ValueError):
                project(subset)

    def test_only_verified_prior_is_used(self):
        raw = b'<script data-website-id="abc" src="https://counter.example/script.js"></script><a href="https://counter.example/share/public">Stats</a>'
        stats, daily = counters({i: 20 for i in range(11, 32)})
        requested = []

        def fetch(url, headers=None):
            requested.append(url)
            u = urlsplit(url)
            if u.path.endswith("share/public"):
                return json.dumps(
                    {"token": "ephemeral", "domain": "site.example", "websiteId": "abc"}
                )
            self.assertIn("x-umami-share-token", headers)
            self.assertEqual(
                parse_qs(u.query)["endAt"], [str(int(period("2026-11")[0].timestamp()) * 1000 - 1)]
            )
            return json.dumps(stats if u.path.endswith("stats") else daily)

        result = measure("site.example", raw, fetch, prior_only=True)
        self.assertEqual((result["model"], result["estimate"]), ("partial-weekday", 600))
        self.assertNotIn("weekCheck", result)
        self.assertEqual(len(requested), 3)
        self.assertNotIn("ephemeral", json.dumps(result))
        self.assertIsNone(measure("other.example", raw, fetch, prior_only=True))
