import unittest
from copy import deepcopy

import numpy as np

from traffic_watch.cn_months import (
    INPUT,
    OUTPUT,
    commercial,
    evaluate,
    summary,
    validate_sites,
    verify_raw,
)
from traffic_watch.disclosures import MANIFEST, validate
from traffic_watch.monthly import W, compare
from traffic_watch.reach import score
from traffic_watch.signal_sources import PUBLIC, STUDIES, load
from traffic_watch.sparse_month import check, homes


class CalendarTest(unittest.TestCase):
    def test_counter_dates_are_unique_complete_and_sum_to_monthly_pv(self):
        days = [{"x": f"2026-11-{i:02}", "y": i} for i in range(1, 31)]
        self.assertEqual(
            sum(
                verify_raw("2026-11", {"pageviews": {"value": 465}}, {"pageviews": days[::-1]})[
                    "days"
                ]
            ),
            465,
        )
        for invalid in [
            days[:-1],
            days + [days[0]],
            days[:-1] + [days[0]],
            days[:-1] + [days[-1] | {"y": 29}],
        ]:
            with self.assertRaises(ValueError):
                verify_raw("2026-11", {"pageviews": 465}, {"pageviews": invalid})

    def test_raw_scope_and_alias_checks(self):
        data = load(INPUT)
        sites = validate_sites(data)
        self.assertEqual(len(sites), 13)
        self.assertEqual(sum(len(s["months"]) for s in sites.values()), 79)
        row = sites["pengs.top"]["months"]["2026-11"]
        self.assertEqual(row["pageviews"], 2301)
        self.assertEqual(row["hosts"]["pengs.top"]["pageviews"], 1740)
        ref = row["hosts"]["pengs.top"]["daily"]
        url = ref["url"]
        for bad in (
            url + "&url=/",
            url.replace("hostname=", "hostname=www."),
            url.replace("1793462400000", "1793462400001"),
            url.replace("Shanghai", "Tokyo"),
        ):
            ref["url"] = bad
            with self.assertRaises(ValueError):
                validate_sites(data)
        ref["url"] = url
        row["hosts"].pop("www.pengs.top")
        with self.assertRaises(ValueError):
            validate_sites(data)

    def test_replay_includes_unranked_sites_and_never_learns_target_pv(self):
        data = load(INPUT)
        panel = load(PUBLIC / "sparse-month.json")
        sites = validate_sites(data)
        cases = evaluate(sites, panel)
        expected = load(OUTPUT)
        for key, rows in cases.items():
            self.assertEqual(rows, expected["cases"][key])
            self.assertEqual(summary(rows), expected["checks"][key])
        self.assertEqual(len(cases["blind"]), 12)
        self.assertEqual([r["host"] for r in cases["cold"]], ["hoa.moe"])
        for host in ("hoa.moe", "pengs.top"):
            changed = deepcopy(sites)
            r = changed[host]["months"]["2026-11"]
            r["pageviews"] *= 10
            for part in r["hosts"].values():
                part["days"] = [v * 10 for v in part["days"]]
                part["pageviews"] *= 10
            trial = evaluate(changed, panel)

            def derived(rows, name):
                return [
                    (r["baseline"], r["estimate"])
                    for r in rows
                    if r["host"] == name and r["month"] == "2026-11"
                ]

            for key, rows in cases.items():
                self.assertEqual(derived(rows, host), derived(trial[key], host))

    def test_sec_month_unit_and_publication_date(self):
        rows = load(MANIFEST)
        validate(rows)
        self.assertEqual(commercial(rows), load(OUTPUT)["cases"]["commercial"])
        r = next(r for r in rows if r.get("month") == "2010-06")
        self.assertEqual(r["monthlyPv"], 236713800)
        for patch in (
            {"monthlyPv": 2367138},
            {"metric": "日均 PV"},
            {"month": "2010-12", "period": "2010-12"},
        ):
            with self.assertRaises(ValueError):
                validate([r | patch])
        self.assertEqual(commercial(rows)[1]["baseline"], 198858900)

    def test_sparse_reference_set(self):
        lines = iter(
            [
                "origin,rank",
                "https://www.example.edu.cn,100000",
                "https://mail.example.edu.cn,100000",
                "https://www.example.org,50000",
                "http://example.net,100000",
            ]
        )
        self.assertEqual(list(homes(lines)), [("www.example.edu.cn", 100000)])
        sparse = load(PUBLIC / "sparse-month.json")
        self.assertEqual(len(sparse["hosts"]), 2988)
        self.assertEqual(len(sparse["peers"]), 17)
        self.assertLess(check(sparse["peers"])["estimate"]["p90"], 2.1)
        idx = load(PUBLIC / "reach-index.json")["rows"]
        self.assertTrue(all(h.removeprefix("www.") not in idx for h in sparse["hosts"]))

    def test_calibration_and_support_gate_are_held_out(self):
        rng = np.random.default_rng(91)
        x = rng.normal(size=(65, len(W)))
        y = rng.normal(size=65)
        original = compare(x, y, 42)
        y[0] += 20
        np.testing.assert_allclose(original[0], compare(x, y, 42)[0])
        frozen = load(STUDIES / "monthly-results.json")
        self.assertEqual(frozen["checks"], load(PUBLIC / "monthly-summary.json"))
        for key, rows in frozen["trials"].items():
            stats = frozen["checks"][key]
            self.assertEqual(stats["count"], len({r["domain"] for r in rows}))
            self.assertEqual(stats["updated"], sum(r["updated"] for r in rows))
            for name, field in [("baseline", "baseline"), ("current", "estimate")]:
                self.assertEqual(
                    stats[name], score(abs(np.log([r[field] / r["actual"] for r in rows])))
                )


class SitemapTest(unittest.TestCase):
    def test_sitemap_scope_and_deduplication(self):
        from traffic_watch.sitemap_month import homepage, parse_map, read_maps

        h = "example.org"
        top = b"<sitemapindex><sitemap><loc>https://example.org/sitemap-0.xml</loc></sitemap></sitemapindex>"
        url = b"<url><loc>https://example.org/post</loc></url>"
        child = b"<urlset>" + url + url + b"</urlset>"
        docs = {"https://example.org/sitemap.xml": top, "https://example.org/sitemap-0.xml": child}
        self.assertEqual(
            read_maps(h, "https://example.org/sitemap.xml", docs.__getitem__)["pages"], 1
        )
        for raw in [
            top.replace(b"example.org", b"cdn.example.org"),
            child.replace(b"post", b"post?query"),
            b"<!DOCTYPE urlset>" + child,
            top.replace(b"sitemap-0", b"other"),
        ]:
            with self.assertRaises(ValueError):
                parse_map(raw, h)
        for text in [
            "localhost",
            "http://example.org/",
            "example.org/blog",
            "127.0.0.1",
            "user@example.org",
            "example.org:8000",
        ]:
            with self.assertRaises(ValueError):
                homepage(text)

    def test_production_bounds_and_alias_isolation(self):
        from traffic_watch.sitemap_month import forecast, training

        data = load(INPUT)
        pool = training(data["sites"], load(PUBLIC / "sparse-month.json")["hosts"], structured=True)
        examples = load(PUBLIC / "sitemap-examples.json")
        self.assertEqual(len(pool), 10)
        for h, row in examples.items():
            self.assertEqual(forecast(pool, h, data["examples"][h])["estimate"], row["estimate"])
            self.assertTrue(row["low"] <= row["estimate"] <= row["high"])
        sample = data["sites"]["pengs.top"]["map"]
        a = forecast(pool, "www.pengs.top", sample)
        pool["pengs.top"] = (sample, 3000000)
        self.assertEqual(forecast(pool, "pengs.top", sample), a)
        with self.assertRaises(ValueError):
            forecast(pool, "other.org", sample | {"pages": 1})
