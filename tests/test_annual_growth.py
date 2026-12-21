import unittest
from collections import defaultdict

from traffic_watch.annual_growth import build, interval, local_growth
from traffic_watch.annual_review import review
from traffic_watch.cn_common import root
from traffic_watch.domestic import host
from traffic_watch.signal_sources import PUBLIC, ROOT, STUDIES, load


def county(index, pv=100):
    return dict(
        year=2024, site=f"3101{index:02}0001", host=f"a{index}.gov.cn", kind="portal", pv=pv
    )


class GrowthTests(unittest.TestCase):
    def test_median_change_excludes_target_area_parent_duplicates_and_other_vintages(self):
        previous = county(1)
        pairs = [
            (dict(county(i, v), year=2025), county(i))
            for i, v in [(1, 9999), (2, 150), (3, 200), (4, 9000)]
        ]
        for row in [
            dict(county(5), site="3101010099"),
            dict(county(5), host="sub.a1.gov.cn"),
            dict(county(5), host="sub.a2.gov.cn"),
            dict(county(5), site="3102050001"),
            dict(county(5), kind="department"),
        ]:
            pairs.append((dict(row, year=2025), row))
        pairs.append((dict(county(6), year=2026), dict(county(6), year=2025)))
        estimate = local_growth(previous, pairs)
        self.assertEqual(estimate["estimate"], 200)
        self.assertEqual(estimate["references"], ["a2.gov.cn", "a3.gov.cn", "a4.gov.cn"])
        self.assertIsNone(local_growth(previous, pairs[:3] + pairs[4:]))
        self.assertIsNone(local_growth(dict(previous, site="3190010001"), pairs))
        self.assertIsNone(local_growth(dict(previous, kind="department"), pairs))

    def test_interval_excludes_own_province_and_other_years(self):
        r = dict(year=2025, site="3201010001", estimate=200, pv=100)
        excluded = [dict(r, site="3101010001", pv=999999), dict(r, year=2024, pv=1)]
        self.assertIsNone(interval([r] * 19 + excluded, "3101020001", 2025, 100))
        bounds = interval([r] * 20 + excluded, "3101020001", 2025, 100)
        self.assertEqual((bounds["calibration"], bounds["lower"], bounds["upper"]), (20, 50, 200))

    def test_replay_and_fixed_reference_separation(self):
        rows = load(ROOT / "data/china/reports.json")
        public, study = build(rows, load(PUBLIC / "domestic.json")["forecasts"])
        self.assertEqual(public, load(PUBLIC / "annual-growth.json"))
        self.assertEqual(study, load(STUDIES / "annual-growth.json"))
        refs = defaultdict(set)
        targets = defaultdict(set)
        for r in study["fixedRows"]:
            targets[r["year"]].add(root(r))
            refs[r["year"]].update(root(dict(host=h)) for h in r["references"])
        for year, keys in targets.items():
            self.assertTrue(keys.isdisjoint(refs[year]))
        self.assertEqual(public["summary"]["estimate"]["n"], 111)
        self.assertLess(public["summary"]["estimate"]["p90"], public["summary"]["baseline"]["p90"])
        self.assertEqual(len(public["forecasts"]), 5)

    def test_new_annual_reports_are_separate_and_reproducible(self):
        rows = load(PUBLIC / "cn-additional.json")
        audit = review(rows)
        self.assertEqual(audit, load(PUBLIC / "annual-review.json"))
        known = {host(r) for r in load(ROOT / "data/china/reports.json")}
        self.assertTrue(known.isdisjoint(r["host"] for r in audit["growthRows"]))
        self.assertEqual(audit["growth"]["estimate"]["n"], 13)
        for invalid in [
            dict(rows[0], url="https://example.org/p.pdf"),
            dict(rows[0], sha256="z" * 64),
            dict(rows[0], year=2027),
        ]:
            with self.assertRaises(ValueError):
                review([invalid, *rows[1:]])
        with self.assertRaises(ValueError):
            review([*rows, rows[0]])
