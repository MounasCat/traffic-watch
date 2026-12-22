import json
import unittest
from copy import deepcopy
from urllib.parse import parse_qs, urlsplit

import numpy as np

from traffic_watch.cn_months import (
    INPUT,
    OUTPUT,
    dwell_cases,
    dwell_estimate,
    dwell_training,
    earlier_cases,
    summary,
    target_metrics,
    validate_sites,
)
from traffic_watch.public_month import dashboard, measure
from traffic_watch.signal_sources import STUDIES, load
from traffic_watch.sitemap_month import home_links, lookup, read_maps


class TargetTest(unittest.TestCase):
    def test_strict_symmetric_boundary(self):
        rows = [dict(actual=a, estimate=b) for a, b in [(5, 9), (9, 5), (50, 89), (100, 200)]]
        self.assertEqual(target_metrics(rows), {"hits": 1, "worst": 2})
        for name in ("monthly", "regional"):
            data = load(STUDIES / f"{name}-results.json")
            for key, trials in data["trials"].items():
                check = data["checks"][key]["target"]
                self.assertEqual(check["baseline"], target_metrics(trials, "baseline")["hits"])
                self.assertEqual(check["hits"], target_metrics(trials)["hits"])
                self.assertEqual(check["worst"], target_metrics(trials)["worst"])

    def test_earlier_months_use_frozen_leave_site_out_predictions(self):
        data = load(INPUT)
        sites = validate_sites(data)
        keys = data["supplement"]["keys"]
        output = load(OUTPUT)
        reference = output["cases"]["structure"]
        rows = earlier_cases(sites, keys, reference)
        self.assertEqual(rows, output["cases"]["earlier"])
        self.assertEqual(summary(rows), output["checks"]["earlier"])
        self.assertEqual(len(rows), 21)
        self.assertEqual(sum(r["support"] == "structure" for r in rows), 12)
        for h, m in keys:
            sites[h]["months"][m]["pageviews"] *= 7
        changed = earlier_cases(sites, keys, reference)
        for a, b in zip(rows, changed, strict=True):
            self.assertEqual(a | {"actual": b["actual"]}, b)
        with self.assertRaises(ValueError):
            earlier_cases(sites, keys + keys[:1], reference)

    def test_monthly_url_replay_preserves_denominators_and_old_predictions(self):
        output = load(OUTPUT)
        for key, count, before, after in (
            ("structure", 12, 9, 10),
            ("eligible", 8, 7, 8),
            ("earlier", 21, 17, 17),
        ):
            previous = "legacy" + key.title()
            rows = output["cases"][key]
            self.assertEqual(len(rows), count)
            self.assertEqual(target_metrics(output["cases"][previous])["hits"], before)
            self.assertEqual(target_metrics(rows)["hits"], after)
            changed = {r["host"] for r in rows if "unadjusted" in r}
            self.assertEqual(len(changed), 1)
        supported = [r for r in output["cases"]["earlier"] if r["support"] == "structure"]
        self.assertEqual(len(supported), 12)
        self.assertEqual(len({r["host"] for r in supported}), 5)
        self.assertEqual(target_metrics(supported), dict(hits=11, worst=3.5927))

    def test_duration_cannot_learn_from_target_or_future(self):
        sites = validate_sites(load(INPUT))
        rows = dwell_cases(sites)
        self.assertEqual(len(rows), 62)
        self.assertEqual(len({r["host"] for r in rows}), 12)
        host = "pengs.top"
        t = "2026-10"
        trained = dwell_training(sites, host, t)
        for invalid in [(0, 23), (10, None), (-1, 10), (1, -5)]:
            with self.assertRaises(ValueError):
                dwell_estimate(trained, *invalid)
        changed = deepcopy(sites)
        for h, s in changed.items():
            for m, r in s["months"].items():
                if h == host or m >= t:
                    r["pageviews"] *= 10
        np.testing.assert_array_equal(trained, dwell_training(changed, "www." + host, t))
        r = next(r for r in rows if r["host"] == host and r["month"] == t)
        self.assertEqual(r["estimate"], round(r["visits"] + r["seconds"] / r["dwell"]))

    def test_content_and_home_counts_ignore_navigation_and_foreign_links(self):
        h = "blog.example.org"
        links = [
            "/archives/123",
            "/archive/tag/android",
            "/category/web",
            "/blog/news",
            "/blog/news",
            "/2",
            "/",
        ]
        raw = (
            "<urlset>"
            + "".join(f"<url><loc>https://{h}{p}</loc></url>" for p in links)
            + "</urlset>"
        ).encode()
        o = read_maps(h, "https://" + h + "/sitemap.xml", lambda _: raw)
        self.assertEqual((o["pages"], o["content"], o["directories"]), (6, 3, 2))
        home = b'<a href="/x?a=1"></a><a href="/x#y"></a><a href="/"></a><a href="//other.org/x"></a><a href="javascript:void(0)"></a>'
        self.assertEqual(home_links(home, h)["links"], 1)


class PublicMonthTest(unittest.TestCase):
    RAW = b'<script src="https://stats.example.org/js" data-website-id="abc"></script><a href="https://stats.example.org/share/XYZ">Stats</a>'

    def test_unrecognized_counter_falls_back_to_same_host_structure(self):
        def fetch(url, headers=None):
            self.assertIsNone(headers)
            if url == "https://independent.example/":
                return self.RAW
            if url == "https://stats.example.org/api/share/XYZ":
                return b"{}"
            self.assertEqual(url, "https://independent.example/sitemap.xml")
            body = "".join(
                f"<url><loc>https://independent.example/blog/{i}</loc></url>" for i in range(40)
            )
            return ("<urlset>" + body + "</urlset>").encode()

        label, result = lookup("independent.example", fetch)
        self.assertIn("试算", label)
        self.assertEqual(result["pages"], 40)
        self.assertLessEqual(result["low"], result["estimate"])
        self.assertLessEqual(result["estimate"], result["high"])

    def test_only_an_explicit_unambiguous_link_and_tracker_pair(self):
        self.assertEqual(dashboard(self.RAW)[:3], ("stats.example.org", "XYZ", "abc"))
        self.assertIsNone(
            dashboard(self.RAW.replace(b"stats.example.org/js", b"cdn.example.org/js"))
        )
        self.assertIsNone(dashboard(self.RAW + self.RAW.replace(b"XYZ", b"OTHER")))
        self.assertIsNone(dashboard(self.RAW.replace(b"/XYZ", b"/XYZ?x=1")))
        meta = dict(websiteId="abc", token="test", domain="other.org")
        for row in [meta, meta | dict(websiteId="def", domain="example.org")]:

            def fetch(url, headers=None, record=row):
                self.assertIsNone(headers)
                return json.dumps(record)

            self.assertIsNone(measure("example.org", self.RAW, fetch))

    def test_monthly_scope_and_daily_reconciliation(self):
        def fetch(url, headers=None):
            parts = urlsplit(url)
            self.assertEqual(parts.netloc, "stats.example.org")
            if parts.path == "/api/share/XYZ":
                self.assertIsNone(headers)
                return json.dumps(dict(websiteId="abc", token="test", domain="example.org"))
            self.assertEqual(headers["x-umami-share-token"], "test")
            query = parse_qs(parts.query)
            self.assertEqual(query["hostname"], ["example.org"])
            self.assertEqual(query["startAt"], ["1793462400000"])
            self.assertEqual(query["endAt"], ["1796054399999"])
            if parts.path == "/api/websites/abc/stats":
                return json.dumps({"pageviews": 30})
            self.assertEqual(parts.path, "/api/websites/abc/pageviews")
            self.assertEqual(query["timezone"], ["Asia/Shanghai"])
            return json.dumps({"pageviews": days})

        days = [dict(x=f"2026-11-{i:02}", y=1) for i in range(1, 31)]
        report = measure("example.org", self.RAW, fetch)
        self.assertEqual(report["pageviews"], 30)
        self.assertNotIn("test", json.dumps(report))
        days.pop()
        with self.assertRaises(ValueError):
            measure("example.org", self.RAW, fetch)
