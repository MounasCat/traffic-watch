import unittest

from traffic_watch.disclosures import (
    MANIFEST,
    OUTPUT,
    check_school_period,
    predict,
    replay,
    validate,
)
from traffic_watch.signal_sources import load


class DisclosureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load(MANIFEST)

    def test_replay_is_deterministic_and_source_matched(self):
        result = replay(self.rows[::-1])
        self.assertEqual(load(OUTPUT), result)
        self.assertEqual(len(result["cases"]), 5)
        self.assertEqual(result["summary"]["depth"]["wins"], 2)
        self.assertEqual(len({r["url"] for r in self.rows}), 53)
        self.assertEqual(len({r["host"] for r in self.rows}), 23)
        for row in result["cases"]:
            a, b = row["before"], row["now"]
            self.assertEqual(int(a["period"][:4]) + 1, int(b["period"][:4]))
            self.assertEqual(a["period"][4:], b["period"][4:])
            self.assertEqual(predict(a["pv"], a["uv"], b["uv"]), row["estimates"])

    def test_ineligible_units_and_wrong_filing_cannot_enter_a_pair(self):
        old = next(r for r in self.rows if r.get("pair") == "auto")
        for patch in (
            dict(metric="月度 UV"),
            dict(period="2013 年 12 月"),
            dict(value="569万"),
            dict(url=old["url"].replace("1527636", "1509646")),
            dict(kind="网站自述"),
        ):
            with self.assertRaises(ValueError):
                replay([old | patch if r is old else r for r in self.rows])
        with self.assertRaises(ValueError):
            replay([r for r in self.rows if r is not old])

    def test_missing_year_is_not_bridged(self):
        rows = [r for r in self.rows if r.get("pair") != "video" or r["period"] != "2013 年 12 月"]
        self.assertEqual(len(replay(rows)["cases"]), 3)

    def test_report_title_controls_year_even_when_path_differs(self):
        title = "东南大学2016~2017学年信息公开年度工作报告"
        check_school_period("2016–2017 学年", title, title)
        with self.assertRaises(ValueError):
            check_school_period("2017–2018 学年", title, title)
        with self.assertRaises(ValueError):
            validate([self.rows[0] | {"url": "https://bsu.edu.cn.invalid.example/"}])
        with self.assertRaises(ValueError):
            validate(self.rows + self.rows[:1])
