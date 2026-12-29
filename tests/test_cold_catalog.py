"""Rebuild the URL-only checker without private evidence or network access."""

import unittest
from unittest.mock import patch

from traffic_watch import cold_catalog, cold_pairs
from traffic_watch.signal_sources import STUDIES
from traffic_watch.small_snapshot import load_snapshot


class CatalogTests(unittest.TestCase):
    def test_catalog_matches_both_readers_and_published_points(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            catalog = cold_catalog.build()
            locked = cold_pairs.locks()
        self.assertEqual(catalog, load_snapshot(cold_catalog.OUTPUT))
        page = cold_catalog.PORTABLE.read_text(encoding="utf-8")
        template = cold_catalog.TEMPLATE.read_text(encoding="utf-8")
        self.assertEqual(cold_catalog.portable(template, catalog), page)
        notice = cold_catalog.PORTABLE.parents[1] / "LICENSE"
        self.assertIn(notice.read_text(encoding="utf-8").strip(), page)
        self.assertNotIn("unsafe-inline", page)
        self.assertEqual(page.count("'sha256-"), 2)
        windows = template.replace("\n", "\r\n")
        self.assertEqual(cold_catalog.portable(windows, catalog), page)
        self.assertEqual(catalog["invitations"], 177)
        self.assertEqual(catalog["invitationPoints"], 169)
        history = catalog["comparison"]
        self.assertEqual(len(history), 45)
        self.assertTrue(all(len(item) == 8 for item in history))
        self.assertEqual(
            [sum(0 <= row[col] < 180 for row in history) for col in range(1, 8)],
            [27, 28, 30, 26, 26, 27, 24],
        )
        self.assertEqual(
            [sum(row[col] >= 0 for row in history) for col in range(1, 8)],
            [44, 44, 44, 42, 42, 42, 42],
        )
        homepage = catalog["homepageComparison"]
        self.assertEqual(len(homepage), 45)
        self.assertTrue(all(len(r) == 9 for r in homepage))
        self.assertEqual(
            [sum(0 <= row[i] < 180 for row in homepage) for i in range(1, 9)],
            [14, 16, 20, 20, 15, 17, 19, 19],
        )
        unmapped = [r for r in homepage if r[0] & 8]
        self.assertEqual(len(unmapped), 6)
        self.assertEqual(
            [sum(0 <= r[i] < 180 for r in unmapped) for i in range(1, 5)], [3, 3, 3, 3]
        )
        rows = catalog["sites"]
        self.assertEqual(len(rows), 564)
        self.assertEqual(sum("estimate" in r for r in rows.values()), 555)
        allowed = {
            "batch",
            "day",
            "basis",
            "estimate",
            "experimental",
            "activity",
            "homeLinks",
            "inventory",
            "low",
            "high",
            "peers",
            "thin",
        }
        evidence = {}
        for batch, (commit, filename) in catalog["sources"].items():
            self.assertRegex(commit, "^[0-9a-f]{40}$")
            source = load_snapshot(STUDIES / filename)
            evidence[batch] = source if batch == "control" else source["sites"]
        for host, row in rows.items():
            self.assertIn(host, evidence[row["batch"]])
            self.assertLessEqual(set(row), allowed)
            if host in locked:
                point = locked[host]["primary"]
                self.assertEqual(row.get("estimate"), point["estimate"] if point else None)
            self.assertEqual(
                "activity" in row,
                row["batch"] in {"homes", "owners"} and "estimate" in row,
            )
            self.assertEqual(
                "homeLinks" in row,
                row["batch"] in {"homes", "owners"} and row["basis"] == "homepage",
            )
            if item := row.get("inventory"):
                self.assertEqual(row["basis"], "homepage")
                self.assertEqual(evidence["inventory"][host]["check"]["estimate"], item["estimate"])
                self.assertEqual(evidence["inventory"][host]["check"]["articles"], item["articles"])
        self.assertEqual(sum("inventory" in r for r in rows.values()), 23)
        self.assertEqual(sum("homeLinks" in r for r in rows.values()), 112)
        self.assertEqual(rows["b.ncii.cn"]["homeLinks"], 1606)
        self.assertEqual(rows["ameow.xyz"]["activity"], 2437)
        self.assertEqual(rows["blog.ybyq.wang"]["basis"], "abstained")
        self.assertTrue(rows["foldcraftlauncher.cn"]["thin"])

    def test_inline_json_is_inert(self):
        page = '<script id="archive" type="application/json">{}</script>'
        injected = cold_catalog.embed(page, {"data": "</script><b>sample</b>"})
        self.assertEqual(injected.count("</script>"), 1)
        self.assertNotIn("<b>", injected)
        for invalid in ("", page + page, page.removesuffix("</script>")):
            with self.assertRaises(ValueError):
                cold_catalog.embed(invalid, {})
