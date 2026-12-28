"""Guard the additional controls and retrospective author-count comparison."""

import unittest
from copy import deepcopy

from traffic_watch import cold_calendar, cold_controls, cold_issue_calendar
from traffic_watch.cold_followup import pinned
from traffic_watch.signal_sources import STUDIES
from traffic_watch.small_snapshot import load_snapshot


class ControlsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = cold_controls.observations()
        cls.other = {r["host"] for r in cls.rows}
        cls.ref = pinned("controls", cold_controls.DIGEST)

    def test_controls_never_expand_the_original_sample(self):
        self.assertEqual(len(self.other), 9)
        self.assertFalse(self.other & cold_calendar.frozen().keys())
        self.assertEqual(len(self.rows), 43)
        self.assertEqual(sum(cold_calendar.DAYS[r["month"]] for r in self.rows), 1308)
        self.assertEqual(len({(r["host"], r["month"]) for r in self.rows}), 43)
        anchor = [r for r in self.rows if r["month"] == cold_calendar.BASE]
        self.assertEqual(sum(r["filing"] for r in anchor), 2)
        for group, total in [(anchor, [2, 3]), (self.rows, [13, 12])]:
            self.assertEqual(
                [sum(cold_calendar.hit(r[v], r["actual"]) for r in group) for v in ("V37", "V40")],
                total,
            )

    def test_ranked_control_cannot_borrow_a_map_from_another_page(self):
        host = "hoa.moe"
        item = self.ref[host]
        source = load_snapshot(STUDIES / (item["panel"] + ".json"))["sites"][host]
        self.assertEqual(cold_controls.estimates(host, item, source), {"V37": 445, "V40": 681})
        with self.assertRaisesRegex(ValueError, "Mismatched"):
            cold_controls.estimates(host, dict(item, map=True), source)
        with self.assertRaisesRegex(ValueError, "Different homepage"):
            cold_controls.estimates(
                host, dict(item, home=dict(item["home"], homeSha256="f" * 64)), source
            )
        with self.assertRaisesRegex(ValueError, "Shared host"):
            cold_controls.estimates(host, item, dict(source, source={host: [], "www." + host: []}))

    def test_related_training_rows_are_excluded(self):
        self.assertEqual(self.ref["seasir.top"]["peers"], 35)
        self.assertTrue(all(r["peers"] == 36 for h, r in self.ref.items() if h != "seasir.top"))

    def test_author_dates_and_censoring(self):
        data = pinned("issue-calendar", cold_issue_calendar.DIGEST)
        counts = cold_issue_calendar.authors(data, self.other)
        self.assertEqual(len(counts), 54)
        self.assertEqual(counts["blog.0y.hk"]["2025-11"], 0)
        self.assertEqual(counts["blog.0y.hk"]["2026-11"], 2)
        self.assertEqual(set(counts["2aran.com"].values()), {0})
        for change in (
            "cutoff",
            "capped",
            "non_monotone",
            "changed_anchor",
            "boolean",
            "too_many",
            "missing",
        ):
            new = deepcopy(data)
            sheet = new["sites"]
            line = sheet["blog.0y.hk"][1]
            if change == "cutoff":
                new["observedBeforeUTC"][3] = "2026-02-01"
            elif change == "capped":
                del sheet["gorpeln.top"]
            elif change == "non_monotone":
                line[0] = 1
            elif change == "changed_anchor":
                sheet["blog.0y.hk"][0] += 1
            elif change == "boolean":
                line[0] = False
            elif change == "too_many":
                line[-1] = 101
            else:
                del line[0]
            with self.subTest(change=change), self.assertRaises(ValueError):
                cold_issue_calendar.authors(new, self.other)

    def test_earlier_period_does_not_absorb_the_anchor_or_controls(self):
        result = cold_issue_calendar.replay(include_rows=True)
        for split, expected in [
            ("site", ((45, 30, 31), (193, 97, 98))),
            ("source", ((45, 27, 28), (193, 93, 95))),
            ("controls", ((9, 3, 4), (34, 9, 12))),
        ]:
            for name, (n, before, after) in zip(("november", "earlier"), expected, strict=True):
                row = result[split][name]["all"]
                self.assertEqual(
                    (row["before"]["eligible"], row["before"]["hits"], row["after"]["hits"]),
                    (n, before, after),
                )
        group = result["site"]["earlier"]
        self.assertEqual(group["transfer"]["changed"], 0)
        self.assertEqual(group["filing"]["before"]["hits"], 26)
        self.assertEqual(group["filing"]["after"]["hits"], 25)
        bad = result["controls"]["rows"]
        with self.assertRaisesRegex(ValueError, "Repeated"):
            cold_issue_calendar.summarize(bad + [bad[0]])
