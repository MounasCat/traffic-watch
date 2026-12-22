import json
import unittest
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from traffic_watch.cn_benchmark import features, folds, model, paired, signals_of, temporal
from traffic_watch.cn_common import score
from traffic_watch.cn_reports import government, parse

SOURCE = "https://www.suzhou.gov.cn/sample"
FORM = """门户网站工作年度报表（2025年度）
网站名称 苏州市人民政府门户网站 首页网址 https://www.suzhou.gov.cn/
主办单位 市政府办公室 网站类型 政府门户网站 政府网站标识码 3205000002
独立用户访问总量（单位：个）10260520 网站总访问量（单位：次）19,519,093
信息发布（单位：条）总数 15646 概况类信息更新量 76"""


class Reports(unittest.TestCase):
    def test_histogram_baseline_and_published_folds(self):
        # A retired model name must not silently run a different regressor.
        with self.assertRaises(ValueError):
            model("light")
        with threadpool_limits(limits=1):
            x = np.arange(16).reshape(-1, 1)
            reg = model("hist").fit(x, np.log1p(x[:, 0]))
            self.assertEqual(reg.n_iter_, 50)
            self.assertTrue(np.isfinite(reg.predict(x)).all())

        root = Path(__file__).resolve().parents[1]
        held = json.loads((root / "data/china/holdouts.json").read_text())
        metrics = json.loads((root / "live/src/data/cn-metrics.json").read_text())
        for key in ("rankedSite", "rankedRegion", "allSite", "allRegion"):
            with self.subTest(split=key):
                actual = np.array([row["pv"] for row in held[key]])
                predicted = np.array([row["hist"] for row in held[key]])
                self.assertEqual(score(actual, predicted), metrics[key]["hist"])
                self.assertEqual(len(actual), metrics[key]["public"]["n"])

    def test_annual_form_and_pdf_order(self):
        row = parse(FORM, SOURCE)
        self.assertEqual((row["pv"], row["uv"], row["posts"]), (19519093, 10260520, 15646))
        alt = (
            FORM.split("独立用户")[0]
            + "独立用户访问总10260520量（单位：个）网站总访问量19519093（单位：次）总数15646信息发布"
        )
        self.assertEqual(parse(alt, SOURCE), row)
        for text in [
            FORM + FORM,
            FORM.replace("政府门户网站 政府", "部门网站 政府"),
            FORM.replace("19,519,093", "200"),
            FORM.replace("2025年度", ""),
        ]:
            self.assertIsNone(parse(text, SOURCE))

    def test_exact_domains_and_no_current_outcome_leakage(self):
        self.assertTrue(government(SOURCE))
        self.assertFalse(government(SOURCE.replace(".cn/", ".cn.invalid/")))
        row = parse(FORM, SOURCE)
        s = {"suzhou.gov.cn": [[120, 160, None], [None] * 3]}
        self.assertEqual(signals_of(row, s), [140, 2, None, 0])
        self.assertEqual(signals_of({**row, "host": "sub.suzhou.gov.cn"}, s), [None, 0, None, 0])
        self.assertEqual(features(row, s), features({**row, "uv": 3, "pv": 10, "posts": 4}, s))

    def test_groups_and_metrics(self):
        rows = [
            dict(site=str(i // 2 + 11) + "00000001", host=f"www.site{i // 2}.gov.cn")
            for i in range(10)
        ]
        for region in (True, False):
            for train, test in folds(rows, region):
                self.assertFalse(
                    {rows[i]["site"][:2] for i in train} & {rows[i]["site"][:2] for i in test}
                )
        v = np.arange(1, 10)
        self.assertEqual(paired(v, v * 2, v)["wins"], 9)

    def test_future_values_do_not_change_forecasts(self):
        rows = [
            dict(site=str(i + 11) + "00000002", year=y, pv=(i + 1) * 1000 + y, posts=40 + i)
            for i in range(10)
            for y in range(2020, 2026)
        ]
        before = temporal(rows)
        for row in rows:
            if row["year"] == 2025:
                row["pv"] *= 50
        self.assertTrue(before)
        self.assertEqual([r["lag"] for r in before], [r["lag"] for r in temporal(rows)])
