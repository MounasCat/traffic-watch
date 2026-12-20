"""Isolation, measurement semantics and reproducibility of the external panels."""

import unittest
from unittest.mock import patch

import numpy as np
from lxml import html
from sklearn.model_selection import KFold

from traffic_watch import sector_sources as source
from traffic_watch import sector_study as study
from traffic_watch.signal_sources import PUBLIC, STUDIES, load


class TestSources(unittest.TestCase):
    def test_acpm_checks_month_and_scope(self):
        header = (
            "<tr>"
            + "".join(
                f"<th>{x}</th>"
                for x in [
                    "Rank",
                    "",
                    "Sites",
                    "Visites Totales",
                    "",
                    "",
                    "",
                    "Pages Vues Totales",
                    "",
                ]
            )
            + "</tr>"
        )
        markup = (
            "<h1>NOVEMBRE 2026</h1><table>"
            + header
            + '<tr><td>1</td><td></td><td><a href="/les-membres/support/4-1-1/a">A</a></td><td>3 200</td><td></td><td></td><td></td><td>6 400</td><td></td></tr></table>'
        )
        record = next(source.acpm_rows(html.fromstring(markup)))
        self.assertEqual((record["visits"], record["pv"]), (3200, 6400))
        for bad in ("OCTOBRE 2026", "NOVEMBRE 2025"):
            with self.assertRaises(ValueError):
                list(source.acpm_rows(html.fromstring(markup.replace("NOVEMBRE 2026", bad))))
        page = '<span class="support-informations-card-domains-count">2</span><div id="support-informations-domains-list"><span>a.fr</span><span>b.fr</span></div><table><tr><td>Novembre 2026</td><td>3200</td><td></td><td></td><td></td><td>6400</td></tr></table>'
        self.assertEqual(source.confirm_scope(html.fromstring(page), record), ["a.fr", "b.fr"])
        for bad in (page.replace("6400", "6600"), page.replace("<span>b.fr</span>", "")):
            with self.assertRaises(ValueError):
                source.confirm_scope(html.fromstring(bad), record)

    def test_only_todays_counts(self):
        page = html.fromstring("""<table><tr><th>Návštěvy (zhlédnutí)</th></tr>
        <tr><th>dnes</th></tr>
        <tr id="_22"><td></td><td><a href="https://www.example.cz/">Shop</a></td>
        <td>556.2</td><td>1385686</td><td>19 <small>(35)</small></td>
        <td>Dec</td><td>348</td><td><a href="/stat/22/">Statistics</a></td></tr></table>""")
        self.assertEqual(
            list(source.czech_rows(page)), [dict(host="example.cz", code="22", visits=19, pv=35)]
        )

    def test_cross_publisher_conflicts(self):
        rows = [
            dict(domains=["one.fr", "x.abc.net"]),
            dict(domains=["abc.net"]),
            dict(domains=["other.fr"]),
        ]
        self.assertEqual(study.independent(rows), rows[2:])


class TestTransfer(unittest.TestCase):
    def test_calibration_rank(self):
        self.assertEqual(study.radius(np.arange(9.0)), 8.0)
        self.assertEqual(study.radius(np.arange(19.0)), 17.0)
        with self.assertRaises(ValueError):
            study.radius(np.ones(8))

    def test_model_selection_never_sees_calibration_or_test_labels(self):
        x = np.log(np.arange(1, 61))
        y = np.linspace(0.2, 0.9, 60)
        fit, cal = np.arange(30), np.arange(30, 40)
        with patch.object(study, "train_test_split", return_value=(fit, cal)):

            def run():
                return study.learn(x, y, np.arange(40), 42, cold=False)

            a = run()
            y[40:] += 1000
            self.assertEqual(a, run())
            y[30:40] += 10
            b = run()
            self.assertEqual(a[0], b[0])
            self.assertNotEqual(a[1], b[1])

    def test_public_estimator_cannot_use_visits_or_heldout_pv(self):
        panel = load(STUDIES / "sectors.json")
        rows = [r for r in study.independent(panel["fr"]["rows"]) if "graph" in r and "chrome" in r]
        self.assertEqual(len(rows), 171)
        saved = load(STUDIES / "sector-predictions.json")["public"]
        for r in rows:
            del r["visits"]
        _, test = next(KFold(5, shuffle=True, random_state=42).split(rows))
        for i in test:
            rows[i]["pv"] *= 10
        with study.threadpool_limits(limits=1):
            new = study.evaluate(rows, cold=True)
        for i in test:
            tag = rows[i]["path"]
            for model in ("local", "transfer"):
                self.assertEqual(new["records"][tag][model], saved["records"][tag][model])

    def test_shipped_tables_and_coverage(self):
        data = load(STUDIES / "sectors.json")
        tests = load(STUDIES / "sector-predictions.json")
        self.assertEqual(study.compact(data, tests), load(PUBLIC / "sectors.json"))
        self.assertEqual(len(data["fr"]["rows"]), 269)
        self.assertEqual(len(data["cz"]["rows"]), 651)
        self.assertEqual(len(tests["public"]["splits"]), 5)
        for results in tests.values():
            self.assertEqual(results["n"], len(results["records"]))
            for key, m in results["methods"].items():
                covered = 0
                for r in results["records"].values():
                    estimate, low, high = r[key]
                    self.assertLessEqual(low, estimate)
                    self.assertLessEqual(estimate, high)
                    covered += int(low <= r["pv"] <= high)
                self.assertEqual(m["covered"], covered)
