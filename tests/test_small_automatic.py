"""Check how a URL becomes a forecast, without touching a publisher's live counter."""

import json
import unittest
from copy import deepcopy

from traffic_watch import small_automatic, small_partial
from traffic_watch.public_month import dashboard, discover
from traffic_watch.signal_sources import STUDIES, load


class AutomaticTest(unittest.TestCase):
    tag = b'<script src="https://stats.example.org/script.js" data-website-id="abc"></script>'
    module = b'<astro-island component-url="/_astro/UmamiStats.vx90.js"></astro-island>'
    source = b'<a href="https://github.com/org/example/"><img alt="Site source"></a>'
    widget = b"""
        const UMAMI_CONFIG = {shareUrl:"https://stats.example.org/share/panel"};
        shareLink = UMAMI_CONFIG.shareUrl;
        <a href={shareLink}>View</a>"""
    repository = dict(
        full_name="org/example",
        private=False,
        default_branch="main",
        homepage="https://example.org/",
    )

    def test_widget_needs_exact_reciprocal_links_and_a_public_anchor(self):
        calls = []

        def discover_widget(raw, meta=None, code=None):
            calls.clear()

            def fetch(url):
                calls.append(url)
                if url == "https://api.github.com/repos/org/example":
                    return json.dumps(self.repository if meta is None else meta).encode()
                self.assertEqual(
                    url,
                    "https://raw.githubusercontent.com/org/example/main/src/components/widget/UmamiStats.svelte",
                )
                return self.widget if code is None else code

            return discover("example.org", self.tag + raw, fetch)

        raw = self.module + self.source
        self.assertEqual(discover_widget(raw)[:3], ("stats.example.org", "panel", "abc"))
        self.assertEqual(len(calls), 2)
        for invalid in (
            self.module,
            self.source,
            raw.replace(b"Site source", b"Theme"),
            raw.replace(b"<a ", b'<a rel="nofollow" '),
            raw.replace(b"org/example/", b"org/../"),
            raw + self.source.replace(b"org/example/", b"other/example/"),
            b'<meta name="robots" content="none">' + raw,
            raw.replace(b"/_astro/", b"https://example.org/_astro/"),
        ):
            self.assertIsNone(discover_widget(invalid))
            self.assertEqual(calls, [])
        for patch in (
            dict(private=True),
            dict(homepage="https://www.example.org"),
            dict(full_name="org/elsewhere"),
            dict(default_branch="../../main"),
        ):
            self.assertIsNone(discover_widget(raw, self.repository | patch))
            self.assertEqual(len(calls), 1)
        for code in (
            self.widget.split(b"<a")[0],
            self.widget.replace(b"stats.example.org", b"other.example.org"),
            self.widget.replace(b"UMAMI_CONFIG.shareUrl", b"privateLink"),
        ):
            self.assertIsNone(discover_widget(raw, code=code))

    def test_explicit_link_endpoint_and_trailing_slash(self):
        literal = b'<script>window.stats = {endpoint:"https://stats.example.org",shareUrl:"https://stats.example.org/share/panel/"}</script>'
        self.assertEqual(dashboard(self.tag + literal)[1], "panel")
        self.assertIsNone(dashboard(self.tag + literal.replace(b'org",', b'org.other",')))
        self.assertIsNone(dashboard(self.tag + literal.replace(b"panel/", b"panel//")))

    def test_partial_replay_does_not_upgrade_an_observation(self):
        data = load(small_partial.INPUT)
        self.assertEqual(small_partial.replay(data), load(small_partial.RESULTS))
        h = "inn.nightbugclub.cn"
        row = data["sites"][h]
        site = load(STUDIES / "cn-followup.json")["sites"][h]
        self.assertNotIn("2026-10", site["months"])
        self.assertEqual(small_partial.predict(h, site, row)["estimate"], 375)
        missing = deepcopy(data)
        missing["sites"][h] = None
        fallback = next(r for r in small_partial.replay(missing)["rows"] if r["host"] == h)
        self.assertEqual(fallback["automaticPartial"], fallback["cold"])
        for patch in (
            {"total": row["total"] + 1},
            {"signal": row["signal"][:-1]},
            {"daily": dict(row["daily"], url=row["daily"]["url"] + "&path=/")},
            {"target": 382},
        ):
            with self.assertRaises(ValueError):
                small_partial.predict(h, site, row | patch)

    def test_locked_projection_rejects_tampering(self):
        host = "inn.nightbugclub.cn"
        site = load(STUDIES / "cn-followup.json")["sites"][host]
        row = load(small_partial.INPUT)["sites"][host]
        fixed = {"v36": {"estimate": 2000}, "capacity": {"estimate": 1000}}
        responses = {k: row[k] for k in ("stats", "daily")}
        projection = dict(
            route="home",
            method="partial-weekday",
            responses=responses,
            days=row["signal"],
            point=375,
            forecasts={"v36": 375, "capacity": 375},
        )
        small_automatic.verify(host, site, fixed, projection)
        for patch in (
            dict(point=380),
            dict(route="unmatched"),
            dict(method="prior-weekday"),
            dict(responses=None),
        ):
            with self.assertRaises(ValueError):
                small_automatic.verify(host, site, fixed, projection | patch)
        none = dict(
            route="absent",
            method="home-structure",
            responses=None,
            point=None,
            forecasts={"v36": 2000, "capacity": 1000},
        )
        small_automatic.verify(host, site, fixed, none)
