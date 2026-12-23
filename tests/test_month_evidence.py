"""Keep source scope, calendar boundaries and incomplete records explicit."""

import json
import unittest
from datetime import date, timedelta

from traffic_watch import (
    counter_51,
    ga4_views,
    legado_bounds,
    owner_charts,
    playlist,
    waline_bounds,
)


class EvidenceTest(unittest.TestCase):
    def test_ga4_rejects_missing_duplicate_zero_and_mismatched_totals(self):
        start = date(2026, 4, 1)
        n = (date(2026, 12, 1) - start).days
        daily = [{"date": str(start + timedelta(i)), ga4_views.METRIC: 2} for i in range(n)]

        def replay(rows, total=None):
            return ga4_views.aggregate(
                dict(
                    startDate=ga4_views.FIRST,
                    endDate=ga4_views.LAST,
                    daily=rows,
                    totals={
                        ga4_views.METRIC: sum(x[ga4_views.METRIC] for x in rows)
                        if total is None
                        else total
                    },
                )
            )

        self.assertEqual(replay(daily)["2026-11"], {"days": 30, ga4_views.METRIC: 60})
        for patch in [
            [],
            [daily[0]] * 2,
            *[[daily[0] | {ga4_views.METRIC: v}] for v in (0, True, 1.5, -1)],
        ]:
            with self.assertRaises(ValueError):
                replay(patch + daily[1:])
        with self.assertRaises(ValueError):
            replay(daily, 3)
        with self.assertRaises(ValueError):
            ga4_views.verify(b"{}")

    def test_playlist_uses_the_same_utc_midnight_twice(self):
        summary = playlist.read_summary()
        self.assertEqual(summary["monthlyPageviews"], {"2026-10": 3019, "2026-11": 5230})
        with self.assertRaises(ValueError):
            playlist.utc_time("2026-11-01T01:00:00+08:00")
        first = dict(fetched_at="2026-10-11T01:00:00Z", total_page_views=10, page_views_today=2)
        second = dict(first, fetched_at="2026-10-11T03:00:00Z", total_page_views=13)
        with self.assertRaisesRegex(ValueError, "Conflicting midnight"):
            playlist.reconstruct([first, second], summary)
        with self.assertRaisesRegex(ValueError, "Cumulative counter"):
            playlist.reconstruct([first, dict(second, total_page_views=9)], summary)
        with self.assertRaises(ValueError):
            playlist.project(b"{}", summary)

    def test_publisher_charts_are_not_single_host_labels(self):
        zh, fo, _ = owner_charts.read_manifest()
        values = owner_charts.series(zh)
        self.assertFalse(zh["strictEligible"])
        self.assertEqual(fo["status"], "unresolved-coverage")
        items = [
            dict(date=month + "-01", pageviews=n, visitors=0)
            for month, n in (values | {"2026-12": 1}).items()
        ]
        chart = dict(
            period="month",
            unit="month",
            generatedAt="2026-12-09T03:00:00Z",
            items=items,
            total=sum(values.values()) + 1,
        )

        def check(**patch):
            return owner_charts.validate_zhheo(json.dumps(chart | patch).encode(), zh)

        self.assertEqual(check(), 53182)
        with self.assertRaises(ValueError):
            check(total=0)
        with self.assertRaises(ValueError):
            check(items=items[:-1] + [items[-2]])
        with self.assertRaises(ValueError):
            check(generatedAt="2026-11-30T23:59:59+08:00")

    def test_project_and_domain_pv_stay_separate(self):
        data = counter_51.read_manifest()
        summary = data["sites"]["byr.wiki"]["auditedMonths"]["2026-11"]
        self.assertEqual((summary["hostPageviews"], summary["projectPageviews"]), (2352, 2351))
        days = counter_51.month_dates("2026-11")
        rows = [dict(time=d, pv=1, domain="byr.wiki") for d in days]
        for invalid in (
            rows[1:],
            rows + [rows[-1]],
            [dict(rows[0], domain="www.byr.wiki"), *rows[1:]],
        ):
            with self.assertRaises(ValueError):
                counter_51.report_days(invalid, days, "byr.wiki")
        with self.assertRaises(ValueError):
            counter_51.select_domain(
                dict(total=1, data=[dict(domain="www.byr.wiki", pv=1)]), "byr.wiki"
            )

    def test_cumulative_counters_have_bounds_only(self):
        for module, key, lo, hi in (
            (waline_bounds, "bounds", 47, 57),
            (legado_bounds, "conditionalBounds", 25149, 26625),
        ):
            data = module.verify_offline()
            self.assertIs(data["strictEligible"], False)
            self.assertEqual(data["audit"][key]["2026-11"], {"lower": lo, "upper": hi})
        low, high = waline_bounds.error_range(450, 47, 57)
        self.assertEqual((low, high), (450 / 57, 450 / 47))
        readings = [[f"2026-11-{i:02} 12:00", i, i + 100] for i in range(1, 9)]
        self.assertEqual(legado_bounds.readings(readings, consecutive=True)[-1][-1], 100)
        readings[-1][-1] -= 1
        with self.assertRaisesRegex(ValueError, "reset"):
            legado_bounds.readings(readings, consecutive=True)
