import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from traffic_watch.reviewed import check_records, matches, read, verify_pdf


class ReviewedAnnualTest(unittest.TestCase):
    def test_manifest_is_site_disjoint_from_the_same_year(self):
        rows = read("reviewed")
        check_records(rows)
        for changed in (
            {"url": "https://other.example/data.pdf"},
            {"sha256": "incorrect"},
            {"pv": 1},
            {"site": "000"},
            {"sector": "invalid"},
            {"url": rows[1]["url"]},
            {"review": "sponsor"},
            {"page": 2},
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                check_records([{**rows[0], **changed}, *rows[1:]])

    def test_source_cannot_be_replaced_by_an_article_or_other_site(self):
        r = read("reviewed")[0]
        raw = (
            f"政府网站工作年度报表（2025年度）网站名称{r['name']}首页网址https://{r['host']}/"
            f"主办单位 县政府 政府网站标识码{r['site']} 独立用户访问总量（单位：个）{r['uv']}"
            f"网站总访问量（单位：次）{r['pv']}总数{r['posts']}概况类"
        )
        self.assertTrue(matches(raw, r))
        for edited in (
            raw + raw,
            raw.replace("2025年度", "2024年度"),
            raw.replace(r["site"], "1234512345"),
            raw.replace("网站总访问量", "文章浏览量"),
        ):
            self.assertFalse(matches(edited, r))
        with TemporaryDirectory() as d:
            other = Path(d) / "other.pdf"
            other.write_bytes(b"%PDF Replacement")
            with self.assertRaises(ValueError):
                verify_pdf(other, r)
