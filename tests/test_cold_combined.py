"""Check paired experiment coverage, strict thresholds and network boundaries."""

import unittest
from unittest.mock import patch

from traffic_watch import (
    cold_catalog,
    cold_combined,
    cold_combined_audit,
    cold_combined_study,
    cold_homepage_study,
    cold_inventory_study,
    url_only,
)


class CombinationTests(unittest.TestCase):
    def test_distinct_publisher_snapshots_and_retained_refusal(self):
        audit = cold_combined_audit
        evidence = audit.pinned("combined-audit", audit.DIGEST)
        result = audit.review(evidence)
        self.assertEqual(result["www.talentan.cn"]["partialSum"], 52)
        host = "opensciencelabs.org"
        self.assertIsNone(result[host]["first"])
        self.assertEqual(result[host]["reportedPV"], 1685)
        row = evidence["batches"]["26"]["evidence"]
        with self.assertRaises(ValueError):
            audit.reconcile(host, dict(row, timezone="Asia/Shanghai"))
        row["firstSnapshot"]["days"].pop("2026-11-01")
        with self.assertRaises(ValueError):
            audit.reconcile(host, row)

    def test_integer_rounding_and_no_fabricated_point(self):
        self.assertEqual(cold_combined.point(16, 36), 24)
        self.assertEqual(cold_combined.point(1, 6), 2)
        self.assertEqual(cold_combined.point(7, 1), 3)
        self.assertEqual(cold_combined.point(10**18, 10**18), 10**18)
        self.assertIsNone(cold_combined.point(None, 11))
        self.assertIsNone(cold_combined.point(22, None))
        for bad in (True, 0, 1.5, "55", -1):
            with self.assertRaises(ValueError):
                cold_combined.point(bad, 2)

    def test_one_available_method_and_ordinary_map(self):
        def choose(a, b, *, mapped=False):
            return cold_combined_study.apply(5, a, b, mapped=mapped, primary=3 if mapped else 5)

        self.assertEqual(choose(22, None)["combined"], 22)
        self.assertEqual(choose(None, 11)["combined"], 11)
        self.assertEqual(choose(None, None)["combined"], 5)
        self.assertEqual(choose(16, 36, mapped=True)["availableCombined"], 3)
        self.assertEqual(choose(16, 36)["availableCombined"], 24)
        with self.assertRaises(ValueError):
            cold_combined_study.apply(None, None, 1, mapped=False, primary=None)

    def test_only_an_explicit_github_request_can_supply_a_pair(self):
        host = "blog.example.org"
        calls = []

        def read(url):
            calls.append(url)
            if url.endswith("/robots.txt"):
                return b"User-agent: *\nAllow: /"
            if url.endswith("/sitemap.xml"):
                return b"<urlset><url><loc>https://blog.example.org/posts</loc></url></urlset>"
            self.assertEqual(url, "https://" + host + "/")
            return b"<body>2026-11-20 2026-11-21<a href='/archives'>Posts 36</a><a href='/about'>About</a><a href='/posts/a'>More</a></body>"

        with patch("traffic_watch.cold_links.search", return_value=[0, 0, 0]) as search:
            primary = url_only.estimate(host, inventory_check=True, no_sitemap=True, fetch=read)
            self.assertNotIn("combinedCheck", primary)
            self.assertNotIn("linkCheck", primary)
            mapped = url_only.estimate(host, inventory_check=True, github_links=True, fetch=read)
            self.assertNotIn("combinedCheck", mapped)
            search.assert_not_called()
            calls.clear()

            def compare():
                return url_only.estimate(
                    host, inventory_check=True, github_links=True, no_sitemap=True, fetch=read
                )

            both = compare()
            self.assertEqual(len(calls), 2)
            search.assert_called_once_with(host)
            self.assertEqual(both["estimate"], primary["estimate"])
            self.assertEqual(both["linkCheck"]["owners"], 0)
            paired = cold_combined.point(
                both["inventoryCheck"]["estimate"], both["linkCheck"]["estimate"]
            )
            self.assertEqual(both["combinedCheck"], dict(model="v42-combined", estimate=paired))
            self.assertIn("V42", "\n".join(url_only.describe(both, True)))
            search.side_effect = OSError
            failure = compare()
            self.assertEqual(failure["linkCheck"]["status"], "unavailable")
            self.assertEqual(failure["inventoryCheck"], primary["inventoryCheck"])
            self.assertNotIn("combinedCheck", failure)

    def test_rebuild_every_invitation_with_two_signals(self):
        inventory = cold_inventory_study.invitation_points()
        links = cold_homepage_study.linked_estimates()
        locked = cold_combined_study.invitations(inventory, links)
        self.assertEqual(len(locked), 23)
        host = next(iter(locked))
        links[host] *= 2
        with self.assertRaisesRegex(ValueError, "Mismatched"):
            cold_combined_study.invitations(inventory, links)

    def test_paired_folds_and_natural_map_absence_are_separate(self):
        rows = cold_combined_study.replay()
        metrics = cold_combined_study.summary(rows)
        for panel, changed, before, after in (
            ("site", 12, 20, 20),
            ("source", 12, 19, 19),
            ("transfer", 3, 4, 5),
            ("filing", 5, 7, 6),
            ("controls", 3, 2, 2),
            ("unmapped", 1, 3, 3),
        ):
            self.assertEqual(metrics[panel]["pairs"], changed)
            self.assertEqual(metrics[panel]["citations"]["hits"], before)
            self.assertEqual(metrics[panel]["combined"]["hits"], after)
        self.assertEqual(metrics["source"]["combined"]["largeErrors"], 3)
        self.assertEqual(metrics["site"]["availableCombined"]["hits"], 27)
        for original, corresponding in zip(rows["site"], rows["source"], strict=True):
            self.assertEqual(original["host"], corresponding["host"])
            if original["source"] == "transfer":
                self.assertEqual(original, corresponding)
            if original["mapped"]:
                self.assertEqual(original["primary"], original["availableCombined"])
        self.assertEqual(cold_catalog.error_band(9, 5), 180)
        self.assertEqual(cold_catalog.error_band(5000, 8999), 179)
        self.assertEqual(cold_catalog.error_band(None, 9), -1)
