"""Host, calendar and provenance limits for the five post-holdout observations."""

import hashlib
import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from traffic_watch.cn_external import build as replay_holdout
from traffic_watch.cn_extra_months import INPUT, OUTPUT, check_month, observations, validate
from traffic_watch.cn_months import previous_case
from traffic_watch.signal_sources import PUBLIC, STUDIES, load
from traffic_watch.sitemap_month import lookup

TEAM = "vinci.sdut.edu.cn"
BOOK = "bnbutech.cn"
APP = "www.moecard.app"
NOV = "2026-11"


class SupplementTest(unittest.TestCase):
    def setUp(self):
        self.data = load(INPUT)
        self.sites = self.data["sites"]

    def test_records_match_export_and_original_holdout_is_unchanged(self):
        result = observations(validate(self.data))
        self.assertEqual(result, load(OUTPUT))
        self.assertEqual(len(result["rows"]), 5)
        self.assertEqual(
            sum(
                len(row["hosts"][host]["days"])
                for host, site in self.sites.items()
                for row in site["months"].values()
            ),
            152,
        )
        self.assertEqual(replay_holdout(), load(PUBLIC / "cn-external.json"))
        for host, expected in [(BOOK, (772, 879, 1111)), (APP, (188, 225, 210))]:
            case = previous_case(host, self.sites[host], "2026-07")
            self.assertEqual((case["baseline"], case["estimate"], case["actual"]), expected)

    def test_lookup_merges_only_matching_hosts_and_never_fills_gaps(self):
        for host, months in [
            (TEAM, {NOV: 5831}),
            (APP, {"2026-06": 188, "2026-07": 210, "2026-10": 133}),
            (BOOK, {"2026-06": 772, "2026-07": 1111}),
        ]:
            label, result = lookup(host, self.fail)
            self.assertIn({BOOK: "源码绑定", TEAM: "机器人队分站", APP: "不含应用"}[host], label)
            self.assertEqual(result["hosts"], [host])
            self.assertEqual(result["months"], months)
            self.assertEqual(list(result["months"]), sorted(months))

    def test_no_promotion_of_subsites_or_changed_membership(self):
        for wrong in ("parent", "mirror", "tracker", "release", "panel", "host", "historical"):
            data = deepcopy(self.data)
            sites = data["sites"]
            if wrong == "parent":
                sites[TEAM]["binding"]["domain"] = "sdut.edu.cn"
            if wrong == "mirror":
                sites[BOOK]["source"]["www." + BOOK] = sites[BOOK]["source"][BOOK]
            if wrong == "tracker":
                sites[APP]["tracker"] = sites[TEAM]["tracker"]
            if wrong == "release":
                site = sites[BOOK]
                ref = site["source"][BOOK][-1]
                ref["url"] = ref["url"].replace(ref["url"].split("/")[5], "0" * 40)
            if wrong == "panel":
                sites[BOOK]["share"] += "?private=1"
            if wrong == "host":
                row = sites[TEAM]["months"][NOV]
                row["hosts"]["sdut.edu.cn"] = row["hosts"][TEAM]
            if wrong == "historical":
                original = load(STUDIES / "cn-external.json")["sites"][APP]
                sites[APP]["months"]["2026-10"] = original["months"]["2026-10"]
            with self.subTest(wrong), self.assertRaises(ValueError):
                validate(data)

    def test_two_slices_cover_all_dates_once_and_reconcile_with_month(self):
        part = self.sites[TEAM]["months"][NOV]["hosts"][TEAM]
        halves = part["daily"]
        self.assertEqual([seg["length"] for seg in halves], [15, 15])
        self.assertEqual([sum(part["days"][:15]), sum(part["days"][15:])], [2262, 3569])
        for mutation in ("gap", "duplicate", "overlap", "end", "path", "zero", "month", "reverse"):
            data = deepcopy(self.data)
            r = data["sites"][TEAM]["months"][NOV]["hosts"][TEAM]
            pieces = r["daily"]
            if mutation == "gap":
                pieces.pop()
            if mutation == "duplicate":
                pieces[1] = pieces[0]
            if mutation == "overlap":
                pieces[1]["url"] = pieces[1]["url"].replace("1794758400000", "1794758399999")
            if mutation == "end":
                pieces[1]["url"] = pieces[1]["url"].replace("1796054399999", "1796054400000")
            if mutation == "path":
                r["stats"]["url"] += "&path=%2F"
            if mutation == "zero":
                r["days"][1] += r["days"][0]
                r["days"][0] = 0
            if mutation == "month":
                r["pageviews"] += 1
            if mutation == "reverse":
                pieces.reverse()
            with self.subTest(mutation), self.assertRaises(ValueError):
                validate(data)

    def test_cache_checks_each_date_even_when_the_aggregate_matches(self):
        site = self.sites[TEAM]
        row = site["months"][NOV]
        part = row["hosts"][TEAM]
        with TemporaryDirectory() as temp:
            cache = Path(temp)

            def put(ref, payload):
                raw = json.dumps(payload).encode()
                ref["sha256"] = hashlib.sha256(raw).hexdigest()
                (cache / ref["sha256"]).write_bytes(raw)

            put(part["stats"], {"pageviews": part["pageviews"]})
            bins = [dict(x=f"2026-11-{i:02}", y=v) for i, v in enumerate(part["days"], 1)]

            def write_days():
                for idx, segment in enumerate(part["daily"]):
                    put(segment, {"pageviews": bins[15 * idx : 15 * idx + 15]})

            write_days()
            check_month(TEAM, site, NOV, row, cache)
            # Swapping the two boundary bins keeps every date and the grand total.
            bins[14], bins[15] = bins[15], bins[14]
            write_days()
            with self.assertRaisesRegex(ValueError, "outside"):
                check_month(TEAM, site, NOV, row, cache)
            (cache / part["stats"]["sha256"]).write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Changed evidence"):
                check_month(TEAM, site, NOV, row, cache)
