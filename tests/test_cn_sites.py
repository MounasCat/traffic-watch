import copy
import unittest
from datetime import timedelta

from traffic_watch.cn_sites import (
    campus_series,
    december_series,
    forum_predictions,
    metrics,
    paired_forums,
    replay,
    smooth_school,
)
from traffic_watch.community_sources import INPUT, START, summarize, validate
from traffic_watch.signal_sources import PUBLIC, STUDIES, load


class DomesticSiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.forums = load(INPUT)
        cls.result = load(PUBLIC / "cn-sites.json")

    def test_topic_scope_and_local_midnight(self):
        about = {
            "about": {
                "stats": {k + "_30_days": 1 for k in ["topics", "posts", "users", "active_users"]}
            }
        }

        def topic(i, day, views, visible=True):
            return dict(
                id=i,
                created_at=(START + timedelta(days=day)).isoformat(),
                views=views,
                visible=visible,
                posts_count=4,
            )

        rows = [
            topic(1, -1, 6),
            topic(2, 0, 7),
            topic(2, 0, 8),
            topic(3, 29, 13),
            topic(4, 30, 21),
            topic(5, 10, 90, False),
        ]

        def combine(data):
            return summarize(about, [{"topic_list": {"topics": data}}])

        counts = combine(rows)
        self.assertEqual((counts["visible"], counts["views"], counts["followups"]), (2, 20, 6))
        with self.assertRaises(ValueError):
            combine(rows[1:])
        with self.assertRaises(ValueError):
            combine(rows + [topic(6, 3, -3)])

    def test_manifests_and_published_cases(self):
        validate(self.forums)
        self.assertEqual(len(self.forums), 19)
        self.assertEqual(sum(r["counts"]["visible"] for r in self.forums), 1379)
        self.assertEqual(len(set(r["host"] for r in self.forums)), len(self.forums))
        with self.assertRaises(ValueError):
            validate(self.forums + self.forums[:1])
        invalid = copy.deepcopy(self.forums)
        invalid[0]["sources"].pop(1)
        with self.assertRaises(ValueError):
            validate(invalid)
        for key in ["views", "active", "prior", "paired"]:
            rows = (
                paired_forums(self.forums)
                if key == "paired"
                else forum_predictions(self.forums, key)
            )
            self.assertEqual(metrics(rows), self.result["checks"][key])
            self.assertNotIn("forum.nju-aia.com", [r["host"] for r in rows])
            for a, b in zip(rows, self.result["trials"][key], strict=True):
                self.assertEqual(a["host"], b["host"])
                self.assertAlmostEqual(a["estimate"] / b["estimate"], 1)
        self.assertEqual(self.result["checks"]["prior"]["count"], 14)

    def test_target_counters_are_held_out(self):
        edited = copy.deepcopy(self.forums)
        for field in ("views", "active"):
            edited[0]["counts"][field] *= 100
        for method in (
            paired_forums,
            lambda r: forum_predictions(r, "views"),
            lambda r: forum_predictions(r, "active"),
        ):
            a, b = method(self.forums)[0], method(edited)[0]
            self.assertNotEqual(a["actual"], b["actual"])
            self.assertEqual((a["estimate"], a["baseline"]), (b["estimate"], b["baseline"]))

    def test_periods_cannot_bridge_a_gap_or_switch_units(self):
        series = list(
            campus_series(load(PUBLIC / "cn-campus.json") + load(STUDIES / "campus-scopes.json"))
        )
        cases = replay(series)
        self.assertEqual(len(cases), 21)
        self.assertEqual(len(set(r["name"].split(" · ")[0] for r in cases)), 3)
        self.assertEqual(smooth_school(100, 110), 110)
        self.assertLess(smooth_school(100, 200), 200)
        source = next(t for t in series if t[0][1] == "xxgk.usst.edu.cn" and t[1] == 2025)
        one = source[-1]
        self.assertFalse(replay(campus_series([dict(one, year=2023), one, dict(one, year=2026)])))
        self.assertFalse(
            replay(campus_series([dict(one, year=2024), one, dict(one, year=2026, value="72次")]))
        )
        self.assertFalse(list(campus_series([dict(one, value="100万余次"), dict(one, joint=True)])))
        self.assertEqual(len(replay(december_series(load(PUBLIC / "disclosures.json")), True)), 7)
