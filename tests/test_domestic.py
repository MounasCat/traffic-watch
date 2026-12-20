import unittest
from collections import Counter
from hashlib import sha256
from math import log
from pathlib import Path
from tempfile import TemporaryDirectory

from traffic_watch.cn_common import level
from traffic_watch.cn_directory import LISTING, compile_directory, match_portal
from traffic_watch.domestic import host, radius, supported
from traffic_watch.signal_sources import PUBLIC, ROOT, STUDIES, load


class DirectoryTests(unittest.TestCase):
    def test_only_unambiguous_official_portal_titles(self):
        divisions = {"苏州市": ["3205"], "同名区": ["123401", "343201"], "靖江市": ["321282"]}
        for title in ["苏州市人民政府门户网站", "中国·苏州", "苏州市政府"]:
            self.assertEqual(match_portal(title, divisions), "3205")
        for title in ["苏州市人民政府办公室", "同名区政府", "苏州市教育局", "苏州市", "中国靖江"]:
            self.assertIsNone(match_portal(title, divisions))
        self.assertEqual(match_portal("靖江市政府网", divisions), "321282")

    def test_disagreement_suppresses_category_and_no_implicit_parent(self):
        with TemporaryDirectory() as folder:
            p = Path(folder)
            (p / "cn").mkdir()
            for kind in ["cities", "areas"]:
                (p / kind).write_text("[]")

            def page(slug, hosts):
                data = "".join(
                    f'<div class="CentTxt"><h3><a>机构</a><span>{h}</span></h3></div>'
                    for h in hosts
                )
                (p / "cn" / ("index_" + slug)).write_text(data)
                return sha256(data.encode()).hexdigest()

            page("jiaoyu", ["www.abc.example", "xyz.example", "m.def.example", "abc.example/path"])
            digest = page("jiaoyu_daxue_3", ["abc.example"])
            page("news", ["xyz.example"])
            d = compile_directory(p)
            self.assertEqual(
                d["catalog"],
                {
                    "abc.example": ["高等教育", "jiaoyu_daxue_3"],
                    "m.def.example": ["教育文化", "jiaoyu"],
                },
            )
            self.assertEqual(d["sources"][LISTING.format("jiaoyu_daxue_3")], digest)

    def test_reviewed_portals_match_known_annual_codes(self):
        d = load(STUDIES / "directory.json")
        records = load(ROOT / "data/china/reports.json")
        overlap = set()
        for r in records:
            code = d["portals"].get(host(r))
            if not code:
                continue
            overlap.add(host(r))
            self.assertEqual(r["kind"], "portal")
            self.assertEqual(len(code), 2 + 2 * level(r["site"]))
            self.assertTrue(r["site"].startswith(code))
        self.assertEqual(len(overlap), 28)
        self.assertTrue(
            all(LISTING.format(slug) in d["sources"] for _, slug in d["catalog"].values())
        )


class DomesticTests(unittest.TestCase):
    def setUp(self):
        self.rows = load(ROOT / "data/china/reports.json")
        self.out = load(STUDIES / "domestic-holdouts.json")
        self.snapshot = load(PUBLIC / "domestic.json")
        self.metrics = load(PUBLIC / "domestic-checks.json")

    def test_no_unknown_rank_or_cross_tier_extrapolation(self):
        a = dict(site="3205000001", harmonic=50, pageRank=25)
        b = dict(site="3205010001", harmonic=51, pageRank=26)
        self.assertTrue(supported([a, b], a))
        self.assertFalse(supported([a, b], dict(a, harmonic=51)))
        self.assertFalse(supported([a], b))
        with self.assertRaises(ValueError):
            radius([0] * 19)

    def test_persistence_has_strictly_earlier_calibration(self):
        truth = {(r["site"], r["year"], host(r)): r for r in self.rows}
        changes = {}
        for (site, year, key), r in truth.items():
            prev = truth.get((site, year - 1, key))
            if prev and prev["kind"] == r["kind"]:
                changes.setdefault((r["kind"], year), []).append(abs(log(r["pv"] / prev["pv"])))
        for trial in self.out:
            site, year, key = trial["site"], trial["year"], trial["host"]
            self.assertEqual(trial["pv"], truth[site, year, key]["pv"])
            if trial["group"] in ("department", "portal"):
                estimate = truth[site, year - 1, key]["pv"]
                self.assertEqual(trial["estimate"], estimate)
                factor = radius(changes[trial["group"], year - 1])
                self.assertLess(abs(trial["lower"] - estimate / factor), 1)
                self.assertLess(abs(trial["upper"] - estimate * factor), 1)

    def test_snapshot_no_double_counts_and_honest_denominators(self):
        known = {host(r): r for r in self.rows if r["year"] == 2025}
        for key, f in self.snapshot["forecasts"].items():
            if key in known:
                self.assertEqual(f["year"], 2026)
                self.assertEqual(f["site"], known[key]["site"])
                self.assertEqual(f["estimate"], known[key]["pv"])
            if "site" not in f:
                self.assertNotIn(key, known)
                self.assertIn(key, self.snapshot["catalog"])
        eligible = [t for t in self.out if t.get("supported")]
        self.assertEqual(Counter(t["group"] for t in eligible), {"city": 32, "county": 184})
        for key, check in self.metrics.items():
            selected = [
                t
                for t in self.out
                if (key == "all" and "supported" in t)
                or (key in ["eligible", t["group"]] and t.get("supported"))
                or key == t["group"] + str(t["year"])
            ]
            self.assertEqual(check["estimate"]["n"], len(selected))
            self.assertEqual(check["baseline"]["n"], len(selected))
            coverage = sum(t["lower"] <= t["pv"] <= t["upper"] for t in selected) / len(selected)
            self.assertAlmostEqual(coverage, check["coverage"], places=4)
