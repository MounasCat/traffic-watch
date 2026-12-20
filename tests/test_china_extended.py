import json
import unittest
from pathlib import Path

from traffic_watch.cn_reports import parse
from traffic_watch.cn_sectors import category, validate
from traffic_watch.cn_transfer import (
    COLD,
    WARM,
    cold_start,
    forward,
    prior_sites,
    regional_uncertainty,
    transitions,
)

ROOT = Path(__file__).resolve().parents[1]
FORM = """政府网站工作年度报表（2025年度）
网站名称 西安市教育局 首页网址 https://edu.xa.gov.cn/ 主办单位 西安市教育局
网站类型 □政府门户网站 ☑部门网站 □专项网站 政府网站标识码 6101000038
独立用户访问总量（单位：个）539129 网站总访问量（单位：次）817566
信息发布（单位：条）总数 1576 概况类信息更新量 14"""
LINK = "https://www.xa.gov.cn/annual.pdf"


def panel():
    return [
        dict(
            site=f"{region}0100{i:04}",
            host=f"dept{i}.city{region}.gov.cn",
            name="财政局" if i % 2 else "交通局",
            kind="department" if i < 12 else "portal",
            year=y,
            pv=(3000 + i * 2) * (y - 2020) + region,
            uv=822 + i,
            posts=350 + i,
        )
        for region in (11, 31, 53, 61)
        for i in range(15)
        for y in range(2021, 2026)
    ]


class AnnualExtensions(unittest.TestCase):
    def test_report_types_are_explicit_and_bounded(self):
        self.assertIsNone(parse(FORM, LINK))
        entry = parse(FORM, LINK, departments=True)
        self.assertEqual(category(entry), "教育科技")
        self.assertEqual(entry["host"], "edu.xa.gov.cn")
        for change in [
            FORM.replace("☑部门", "□部门"),
            FORM.replace("□专项", "☑专项"),
            FORM.replace("cn/", "cn.example/"),
            FORM.replace("cn/", "cn/department/"),
            FORM.replace("☑部门网站", "☑专项网站"),
        ]:
            self.assertIsNone(parse(change, LINK, departments=True))

    def test_police_filing_on_a_new_line_is_not_part_of_the_site_id(self):
        separated = FORM.replace("6101000038", "6101000038\n  61010302000\n ICP 备案号")
        self.assertEqual(parse(separated, LINK, departments=True)["site"], "6101000038")
        joined = separated.replace("0038\n  ", "0038")
        self.assertIsNone(parse(joined, LINK, departments=True))

    def test_two_identities_must_not_claim_a_host_in_the_same_year(self):
        item = parse(FORM, LINK, departments=True)
        with self.assertRaises(ValueError):
            validate([item, dict(item, site="6101000039", host="www." + item["host"])])
        with self.assertRaises(ValueError):
            validate([item, dict(item, host="example.gov.cn")])

    def test_cold_start_leaves_province_root_and_future_out(self):
        rows = panel()
        target = rows[4]
        other = dict(rows[-2], host="shared.city11.gov.cn")
        prior = prior_sites([*rows, other], [target], 2025)
        self.assertEqual(len(prior), 45)
        self.assertTrue(
            all(
                r["year"] == 2024 and not r["site"].startswith("11") and r["host"] != other["host"]
                for r in prior
            )
        )
        initial = cold_start(rows, 2025)
        for row in rows:
            if row["year"] == 2025 or row["site"].startswith("11"):
                row.update(pv=88888888, uv=55, posts=7)

        def predicted(data):
            return [[r[k] for k in COLD] for r in data if r["site"].startswith("11")]

        self.assertEqual(len(predicted(initial)), 12)
        self.assertEqual(predicted(initial), predicted(cold_start(rows, 2025)))

    def test_warm_models_use_prior_records_and_skip_changed_hosts(self):
        rows = panel()

        def predictions():
            return [[r[k] for k in WARM] for r in forward(rows, 2024)]

        before = predictions()
        self.assertTrue(before)
        for row in rows:
            if row["year"] >= 2024:
                row.update(pv=4444444, uv=999, posts=None)
        self.assertEqual(predictions(), before)
        self.assertEqual(list(transitions([rows[0], rows[2]])), [])
        self.assertEqual(list(transitions([rows[0], dict(rows[1], host="new.gov.cn")])), [])

    def test_region_resampling_keeps_methods_paired(self):
        rows = [dict(site=s, pv=200, a=200, b=400, c=200) for s in ("1101", "1102", "5301")]
        ci = regional_uncertainty(rows, ("a", "b", "c"), repeats=50)
        self.assertEqual(ci["regions"], 2)
        self.assertEqual(ci["ratioCI"], {"b": [2.0, 2.0], "c": [1.0, 1.0]})

    def test_bundled_reports_and_evaluation_labels_match(self):
        rows = json.loads((ROOT / "data/china/reports.json").read_text())
        validate(rows)
        by_key = {(r["site"], r["year"]): r for r in rows}
        holdouts = json.loads((ROOT / "data/china/holdouts.json").read_text())
        for key in ("cold2024", "cold2025", "forward2024", "forward2025"):
            for r in holdouts[key]:
                actual = by_key[r["site"], r["year"]]
                self.assertEqual(r["pv"], actual["pv"])
                if key.startswith("cold"):
                    self.assertEqual(actual["kind"], "department")
                else:
                    self.assertEqual(r["previous"], by_key[r["site"], r["year"] - 1]["pv"])
