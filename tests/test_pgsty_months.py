"""Offline checks for the scoped PGSTY monthly archive."""

import hashlib
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from traffic_watch import pgsty_months as pg


class PublishedMonths(unittest.TestCase):
    def test_complete_months_only_with_traceable_totals(self):
        sites = pg.load_months()
        self.assertEqual(len(sites), 16)
        self.assertEqual(sum(len(s["months"]) for s in sites.values()), 177)
        self.assertEqual(len(sites["pigsty.cc"]["months"]), 52)
        self.assertEqual(len(sites["vonng.com"]["months"]), 33)
        for host, month, views, days, line in (
            ("pigsty.cc", "2024-02", 6889, 29, 149),
            ("pigsty.cc", "2026-09", 24185, 30, 180),
            ("vonng.com", "2026-08", 22296, 31, 238),
            # Two configured streams, one month total after publisher-side overlap handling.
            ("pgsql.cc", "2026-09", 13366, 30, 95),
        ):
            self.assertEqual(
                sites[host]["months"][month],
                {"pageviews": views, "days": days, "line": line},
            )
        self.assertEqual(sites["pgsql.cc"]["streams"], 2)
        self.assertNotIn("2026-08", sites["exp.pgsty.com"]["months"])
        self.assertTrue(all(max(s["months"]) <= "2026-09" for s in sites.values()))

    def test_no_mutated_counts_or_expanded_scope(self):
        original = json.loads(pg.INPUT.read_text(encoding="utf-8"))
        for edit in ("metric", "timezone", "url", "alias", "days", "pageviews", "line"):
            changed = deepcopy(original)
            if edit in ("metric", "timezone"):
                changed[edit] = "unverified"
            elif edit == "url":
                changed["source"]["downloads"]["ga_monthly.csv"]["url"] += "?different"
            elif edit == "alias":
                changed["sites"]["www.pigsty.cc"] = changed["sites"]["pigsty.cc"]
            else:
                changed["sites"]["pigsty.cc"]["months"]["2026-09"][edit] += 1
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                pg.validate(changed)

    def test_reconcile_sources_and_reject_incomplete_or_duplicate_rows(self):
        # A complete leap month, a missing interior day, and a partial final month.
        header = "site,month,views,recorded_days,start,end\n"
        feb = "example.org,2024-02,29,29,2024-02-01,2024-02-29\n"
        mar = "example.org,2024-03,30,30,2024-03-01,2024-03-31\n"
        apr = "example.org,2024-04,10,10,2024-04-01,2024-04-10\n"
        inventory = (
            "name,start,end,recorded_days,streams,last_synced\n"
            "example.org,2024-02-01,2024-04-10,69,1,2024-04-11\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for case, change in (
                ("valid", ""),
                ("duplicate", feb),
                ("unknown", feb.replace("example.org", "other.org")),
                ("window", feb.replace("02-29", "02-27")),
                ("missing", ""),
            ):
                body = header + (change if case == "window" else feb) + mar + apr
                if case in ("duplicate", "unknown"):
                    body += change
                if case == "missing":
                    body = body.removesuffix(apr)
                samples = {"ga_monthly.csv": body, "ga_sites.csv": inventory}
                hashes = {}
                for name, text in samples.items():
                    (root / name).write_bytes(text.encode())
                    hashes[name] = hashlib.sha256(text.encode()).hexdigest()
                with self.subTest(case=case), patch.dict(pg.FILES, hashes):
                    if case == "valid":
                        self.assertEqual(
                            pg.from_archive(root)["example.org"]["months"],
                            {"2024-02": {"days": 29, "pageviews": 29, "line": 2}},
                        )
                        (root / "ga_monthly.csv").write_bytes(b"changed")
                        with self.assertRaisesRegex(ValueError, "Publisher file changed"):
                            pg.from_archive(root)
                    else:
                        with self.assertRaises(ValueError):
                            pg.from_archive(root)
