"""An observation requires a whole month. Never promote a projection to a measurement."""

import copy
import json
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from traffic_watch import cn_verified, portal_months, previous_month
from traffic_watch.cn_history import registry
from traffic_watch.cn_months import previous_case, verify_part
from traffic_watch.public_month import measure
from traffic_watch.signal_sources import load
from traffic_watch.sitemap_month import lookup


class VerifiedTest(unittest.TestCase):
    def test_replays_original_predictions_and_failures(self):
        public, result = cn_verified.build()
        self.assertEqual(public, load(cn_verified.OUTPUT))
        self.assertEqual(result, load(cn_verified.RESULTS))
        self.assertEqual(len(public["rows"]), 37)
        for k, n, hits in [
            ("v33", 5, 1),
            ("v34", 7, 3),
            ("priorOnly", 5, 4),
            ("withPrior", 7, 5),
            ("rolling", 25, 20),
        ]:
            scored = result["checks"][k]
            self.assertEqual((scored["count"], scored["hits"]), (n, hits))
        self.assertGreater(result["checks"]["v34"]["worst"], 69)
        self.assertEqual(result["checks"]["v34"]["eligible"], 7)
        self.assertEqual(result["checks"]["v34"]["inInterval"], 6)
        host = "imsuk.cn"
        _, record = lookup(host, self.fail)
        self.assertEqual(record["months"]["2026-11"], 2245)
        self.assertNotIn("projection", record)

    def test_altered_scope_month_and_prediction_are_detected(self):
        data, lock = load(cn_verified.INPUT), load(cn_verified.LOCK)
        host = "imsuk.cn"
        site = data["sites"][host]
        part = site["months"]["2026-11"]["hosts"][host]
        with self.assertRaises(ValueError):
            cn_verified.verified(data, dict(lock, sites={}))
        variant = copy.deepcopy(lock)
        variant["sites"][host]["v34"]["estimate"] += 1
        with self.assertRaises(ValueError):
            cn_verified.verified(data, variant)
        for bad in [
            dict(part, days=part["days"][:-1]),
            dict(part, stats=dict(part["stats"], url=part["stats"]["url"] + "&path=/a")),
            dict(
                part, daily=dict(part["daily"], url=part["daily"]["url"].replace(host, "other.cn"))
            ),
        ]:
            with self.assertRaises(ValueError):
                verify_part(site, host, "2026-11", bad)
        cloud = load(cn_verified.INPUT)["sites"]["2aran.com"]
        row = cloud["months"]["2026-11"]["hosts"]["2aran.com"]
        region = "eu" if "/analytics/us/" in row["stats"]["url"] else "us"
        with self.assertRaises(ValueError):
            verify_part(
                dict(cloud, share=f"https://cloud.umami.is/analytics/{region}/share/x"),
                "2aran.com",
                "2026-11",
                row,
            )

    def test_prior_forecast_matches_v30_and_excludes_alias_residuals(self):
        data = load(cn_verified.INPUT)["sites"]
        for h, s in (registry() | data).items():
            if len(s["source"]) != 1 or not {"2026-11", "2026-10"} <= s["months"].keys():
                continue
            days = s["months"]["2026-10"]["hosts"][h]["days"]
            self.assertEqual(
                previous_month.project(days), previous_case(h, s, "2026-11")["estimate"]
            )
        with self.assertRaises(ValueError):
            previous_month.project([100] * 30 + [False])
        errors = {f"{i}.example": 1.2 for i in range(10)}
        errors["www.target.example"] = 100.0
        result = previous_month.forecast("target.example", [10] * 31, "test", errors=errors)
        self.assertEqual((result["sites"], result["estimate"], result["high"]), (10, 300, 360))
        self.assertEqual(previous_month.build(), load(previous_month.OUTPUT))
        for h, expected in previous_month.build().items():
            label, report = lookup(h, self.fail)
            self.assertIn("估算", label)
            self.assertNotIn("2026-11", report["months"])
            self.assertEqual(report["projection"], expected)
        _, record = lookup("blog.z2m.store", self.fail)
        self.assertNotIn("projection", record)

    def test_only_the_verified_public_panel_can_supply_a_lag(self):
        raw = b'<script src="https://stats.example.org/js" data-website-id="abc"></script><a href="https://stats.example.org/share/id">Stats</a>'
        requests = []

        def fetch(url, headers=None):
            requests.append(url)
            parts = urlsplit(url)
            self.assertEqual(parts.netloc, "stats.example.org")
            if parts.path == "/api/share/id":
                self.assertIsNone(headers)
                return json.dumps(dict(websiteId="abc", domain="site.example", token="ephemeral"))
            self.assertEqual(headers["x-umami-share-token"], "ephemeral")
            args = parse_qs(parts.query)
            self.assertEqual(args["hostname"], ["site.example"])
            month = 11 if args["startAt"] == ["1793462400000"] else 10
            n = 29 if month == 11 else 31
            if parts.path.endswith("/stats"):
                return json.dumps({"pageviews": n * 10})
            return json.dumps(
                {"pageviews": [{"x": f"2026-{month}-{i + 1:02}", "y": 10} for i in range(n)]}
            )

        error = {f"domain{i}.cn": 2.0 for i in range(12)}
        with patch.object(previous_month, "residuals", return_value=error):
            result = measure("site.example", raw, fetch, allow_previous=True)
        self.assertEqual((result["priorPv"], result["estimate"]), (310, 300))
        self.assertNotIn("pageviews", result)
        self.assertNotIn("ephemeral", json.dumps(result))
        self.assertEqual(len(requests), 5)
        for disabled in [b'data-domains="another.example"', b'data-auto-track="false"']:
            self.assertIsNone(
                measure(
                    "site.example",
                    raw.replace(b" src=", b" " + disabled + b" src="),
                    self.fail,
                    allow_previous=True,
                )
            )

    def test_no_gaps_in_official_series_and_no_conflation_of_visits(self):
        data = load(portal_months.OUTPUT)
        for host, n in [("www.gov.hk", 129), ("www.moi.gov.tw", 12)]:
            site = data[host]
            self.assertEqual(len(site["months"]), n)
            self.assertIsNone(site["timeZone"])
            self.assertEqual(portal_months.replay(site["months"])["adjusted"]["count"], n - 1)
        self.assertEqual(portal_months.replay({"2026-01": 1, "2026-03": 3})["lag"]["count"], 0)
        with self.assertRaises(ValueError):
            portal_months.moi(b"year,month,visits")
        months = data["www.gov.hk"]["months"]
        raw = []
        for key, value in months.items():
            month = portal_months.MONTHS[int(key[5:]) - 1]
            row = dict(As_of=month + "." + key[2:4], Pageviews=value, Visits=1)
            raw.append(row)
            if key in ("2019-11", "2019-12"):
                raw.append(row.copy())
        self.assertEqual(portal_months.parse_govhk(raw), months)
        raw[47]["Visits"] = 2
        with self.assertRaises(ValueError):
            portal_months.parse_govhk(raw)
