"""Guard the diagnostic against label leakage, scope drift and lost failures."""

import unittest
from dataclasses import replace

from traffic_watch import small_capacity
from traffic_watch import small_undated as study
from traffic_watch.signal_sources import load


class UndatedTest(unittest.TestCase):
    def test_cli_reports_separate_navigation_diagnostic_without_extra_requests(self):
        from traffic_watch.sitemap_month import lookup

        seen = []
        home = "".join(f'<a href="/p/{i}">p</a>' for i in range(83))
        pages = "".join(f"<url><loc>https://school.example/p/{i}</loc></url>" for i in range(232))

        def fetch(url):
            seen.append(url)
            if url == "https://school.example/":
                return home.encode()
            self.assertEqual(url, "https://school.example/sitemap.xml")
            return f"<urlset>{pages}</urlset>".encode()

        label, result = lookup("school.example", fetch, forecast_only=True)
        self.assertEqual(len(seen), 2)
        self.assertIn("尚未", label)
        self.assertEqual(result["model"], "home-structure")
        self.assertEqual(result["group"], "sparse")
        alt = result["sensitivity"]
        self.assertTrue(alt["experimental"])
        self.assertEqual(alt["reason"], "dense-navigation")
        self.assertNotEqual(alt["estimate"], result["estimate"])
        self.assertLessEqual(result["stress"]["low"], min(result["low"], 117, alt["estimate"]))
        self.assertGreaterEqual(result["stress"]["high"], max(result["high"], 34787))

    def test_navigation_evidence_needs_both_dimensions(self):
        reference = [(11, 2.0), (10, 10.0), (33, 1.3)]
        home = {"links": 83}
        mapped = {"pages": 232, "content": 232}
        self.assertEqual(study._weight(home, mapped, reference), (1, "dense-navigation"))
        self.assertEqual(study._weight(home, None, reference), (0, "no-map"))
        self.assertEqual(study._weight(home, mapped, reference[:2]), (0, "few-peers"))
        # A large archive or a short, heavily linked list alone is insufficient.
        self.assertEqual(study._weight({"links": 33}, mapped, reference)[0], 0)
        self.assertEqual(study._weight(home, {"pages": 1000, "content": 1000}, reference)[0], 0)
        weight, _ = study._weight({"links": 45}, {"pages": 100, "content": 100}, reference)
        self.assertTrue(0 < weight < 1)

    def test_five_percent_boundary_is_not_a_trigger(self):
        home = {"links": 8}
        ref = [(11, 2.0), (10, 10.0), (33, 1.3)]
        self.assertEqual(study._weight(home, {"pages": 20, "content": 19}, ref), (0, "sparse"))
        self.assertEqual(study._weight(home, {"pages": 19, "content": 18}, ref), (1, "listings"))

    def test_sensitivity_excludes_target_site_and_www_alias(self):
        homes, sites, pool = small_capacity.panel()
        for h, p in pool.items():
            home = dict(homes[h], archive=False, datedDays=0, daysSince=None)
            snapshot = sites[h].get("map")
            alias = h.removeprefix("www.")
            expected = study.predict(alias, home, snapshot, homes, sites, pool)
            revised = {**pool, h: replace(p, actual=2**50, response=1.0)}
            actual = study.predict(
                "www." + alias, home, snapshot, {**homes, h: None}, {**sites, h: None}, revised
            )
            self.assertEqual(actual, expected)

    def test_keep_replays_and_abstentions_separate(self):
        replay = study.replay()
        self.assertTrue(replay["retrospective"])
        checks = replay["checks"]
        self.assertEqual(checks["development"]["baseline"], checks["development"]["estimate"])
        self.assertEqual(checks["primary"]["baseline"], checks["primary"]["estimate"])
        self.assertEqual(checks["hidden"]["estimate"]["eligible"], 38)
        self.assertEqual(checks["pgsty"]["estimate"]["eligible"], 16)
        self.assertEqual(checks["pgsty"]["estimate"]["abstained"], 3)
        self.assertEqual(checks["pgstyAllMonths"]["estimate"]["sites"], 13)
        fixed = {
            r["host"]: r["revised"]["estimate"] for r in load(small_capacity.RESULTS)["november"]
        }
        self.assertEqual({r["host"]: r["baseline"] for r in replay["groups"]["development"]}, fixed)
