"""V41 size hints are optional, local and separate from pageview measurements."""

import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import patch

from traffic_watch import cold_inventory as inv
from traffic_watch import cold_inventory_audit as audit
from traffic_watch import cold_inventory_study as study
from traffic_watch import url_only


class InventoryTests(unittest.TestCase):
    host = "blog.example.org"
    home = (
        b"<body>2026-11-20 2026-11-21"
        b"<a href='/archives'>Posts 36</a><a href='/about'>About</a>"
        b"<a href='/posts/a'>More</a></body>"
    )

    def parse(self, text):
        return inv.extract(text.encode(), self.host)

    def test_exact_origin_visible_total_only(self):
        label = '<a href="/archives/">文章（<span>73</span>）</a>'
        same = '<a href="https://blog.example.org/posts">73 Posts</a>'
        self.assertEqual(self.parse(label + same), dict(method="archive", articles=73))
        for bad in (
            label + same.replace("73", "74"),
            '<base href="https://example.net/">' + label,
            label.replace("73", "100000"),
            label.replace("文章", "访问"),
            label.replace("/archives/", "/stats/"),
            label.replace("/archives/", "//other.example.org/archives/"),
            label.replace("<span>", '<span style="display: none !important">'),
            label.replace("<span>", '<span aria-hidden="true">'),
            "<footer>" + label + "</footer>",
            '<nav class="pageviews">' + label + "</nav>",
            "<div hidden>" + label + "</div>",
            "<template>" + label + "</template>",
            label.replace("73", "<!--73-->"),
        ):
            with self.subTest(bad):
                self.assertIsNone(self.parse(bad))
        with self.assertRaises(ValueError):
            inv.extract(b"a" * 4_000_001, self.host)

    def test_pagination_needs_a_clear_end_and_single_route(self):
        cards = '<article><a href="/item">Article</a></article>' * 5
        two = '<a href="/page/2/">2</a>'
        third = '<a href="/page/3/">3</a>'
        last = '<a rel="last" href="/page/3/">尾页</a>'
        jump = '<a href="/page/8/">8</a>'
        self.assertEqual(self.parse(cards + two + last)["articles"], 13)
        self.assertEqual(self.parse(cards + two + third + jump)["articles"], 38)
        for links in (
            two + third,
            third + jump,
            two + third + jump.replace("/page/", "/p/"),
            two + jump + last,
            two + jump.replace(">8<", ">88<"),
        ):
            self.assertIsNone(self.parse(cards + links))
        self.assertIsNone(self.parse(two + jump))

    def test_record_cannot_add_counts_or_change_homepage(self):
        record = inv.evidence(self.home, self.host)
        home = dict(homeSha256=record["homeSha256"])
        self.assertEqual(inv.check(record, home)["articles"], 36)
        for item in (
            dict(method="archive", articles=True),
            dict(method="archive", articles=36, pv=1),
            dict(method="pagination", articles=37, pageSize=7, lastPage=5),
        ):
            with self.assertRaises(ValueError):
                inv.check(dict(record, inventory=item), home)
        with self.assertRaises(ValueError):
            inv.check(record, dict(homeSha256="0" * 64))

    def test_inventory_reuses_the_homepage_and_keeps_primary(self):
        origin = "https://" + self.host + "/"
        calls = []
        docs = {
            "robots.txt": b"User-agent: *\nAllow: /",
            "": self.home,
            "sitemap.xml": b"<urlset><url><loc>https://blog.example.org/posts</loc></url></urlset>",
        }

        def fetch(url):
            self.assertTrue(url.startswith(origin))
            calls.append(url[len(origin) :])
            return docs[calls[-1]]

        def estimate(**options):
            calls.clear()
            return url_only.estimate(self.host, fetch=fetch, **options)

        standard = estimate(no_sitemap=True)
        self.assertNotIn("inventoryCheck", standard)
        trial = estimate(no_sitemap=True, inventory_check=True)
        self.assertEqual(calls, ["robots.txt", ""])
        self.assertTrue(trial["sitemapSkipped"])
        check = trial.pop("inventoryCheck")
        self.assertEqual(check["articles"], 36)
        self.assertEqual(check["estimate"], 275)
        self.assertEqual(trial["estimate"], standard["estimate"])
        self.assertEqual(trial["basis"], "homepage")
        mapped = estimate(inventory_check=True)
        self.assertNotIn("inventoryCheck", mapped)
        self.assertEqual(calls, ["robots.txt", "", "sitemap.xml"])
        self.assertNotIn("sitemapSkipped", mapped)
        with self.assertRaises(ValueError):
            estimate(no_sitemap=True, cms_maps=True)
        self.assertEqual(calls, [])
        docs[""] = self.home.replace(b"</body>", b'<div class="pv">Visitors 987654</div></body>')
        self.assertEqual(estimate(no_sitemap=True, inventory_check=True)["inventoryCheck"], check)

    def test_cli_opt_in_is_explicit(self):
        out = StringIO()
        with patch.object(url_only, "estimate", return_value={"estimate": 100}) as call:
            with redirect_stdout(out):
                url_only.main([self.host, "--json", "--no-sitemap", "--inventory-check"])
            self.assertEqual(json.loads(out.getvalue()), {"estimate": 100})
            self.assertTrue(call.call_args.kwargs["inventory_check"])
            self.assertTrue(call.call_args.kwargs["no_sitemap"])
            self.assertFalse(call.call_args.kwargs["github_links"])
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                url_only.main([self.host, "--cms-maps", "--no-sitemap"])
            self.assertEqual(call.call_count, 1)

    def test_historical_and_owner_replays(self):
        self.assertEqual(study.invitations(), dict(archive=15, pagination=8, unavailable=89))
        table = study.summarize(study.historical())
        for group, before, after in [("site", 14, 16), ("unmapped", 3, 3), ("controls", 3, 2)]:
            self.assertEqual(table[group]["masked"]["hits"], before)
            self.assertEqual(table[group]["maskedWithSize"]["hits"], after)
        self.assertEqual(table["site"]["availableWithSize"]["hits"], 27)
        self.assertEqual(table["site"]["maskedWithSize"]["eligible"], 45)

    def test_sparse_calendar_and_scope_exclusions_stay_outside_the_score(self):
        data = audit.pinned("inventory-audit", audit.DIGEST)
        report = audit.review(data)
        self.assertEqual(len(report["exclusions"]), 4)
        host = "blog.shihao.us.kg"
        self.assertEqual(report["incomplete"][host]["absentDates"], 26)
        self.assertEqual(report["incomplete"][host]["recordedPV"], 15)
        data["firstReview"][host] = data["batches"]["21"]["published"]
        with self.assertRaisesRegex(ValueError, "premature"):
            audit.review(data)
