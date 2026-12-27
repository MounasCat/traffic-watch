"""Keep dashboard observations out of the feature and acquisition paths."""

import unittest
from copy import deepcopy
from unittest.mock import patch
from urllib.error import HTTPError

from traffic_watch import cold_home, cold_maps, cold_start, small_snapshot
from traffic_watch.signal_sources import STUDIES
from traffic_watch.sitemap_month import parse_map, read_maps
from traffic_watch.sitemap_scope import Scope
from traffic_watch.small_snapshot import load_snapshot

HOST = "journal.example"
ROOT = f"https://{HOST}/"
URLSET = f"<urlset><url><loc>{ROOT}post</loc></url></urlset>".encode()
HOME = b'<body><a href="/archives">Posts</a><p>2026-11-21</p><p>2026-11-03</p></body>'


def index(*entries):
    urls = "".join(f"<sitemap><loc>{url}</loc></sitemap>" for url in entries)
    return f"<sitemapindex>{urls}</sitemapindex>".encode()


class CmsTest(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.names = ("posts", "categories", "pages", "list-pages", "tags", "docsme")
        self.children = [f"{ROOT}sitemaps/{n}-1.xml" for n in self.names]
        self.maps = {ROOT + "sitemap.xml": index(*self.children)}
        self.maps.update(
            {
                url: URLSET.replace(b"post", name.encode())
                for name, url in zip(self.names, self.children, strict=True)
            }
        )
        self.files = {ROOT: HOME, ROOT + "robots.txt": b"", **self.maps}

    def fetch(self, url):
        self.calls.append(url)
        return self.files[url]

    def test_new_index_is_opt_in_and_replayable(self):
        old = cold_start.receipt(HOST, self.fetch)
        self.assertIsNone(old["site"]["map"])
        self.assertEqual(len(self.calls), 3)
        self.calls.clear()
        change = cold_start.receipt(HOST, self.fetch, cms_maps=True)
        site = change["site"]
        self.assertEqual(change["version"], "v39-cms")
        self.assertEqual(site["map"]["pages"], 6)
        self.assertEqual(self.calls[3:], sorted(self.children))
        rebuilt = small_snapshot.extract_site(
            HOST, HOME, self.maps, site["capturedAt"], scope=Scope.CMS
        )
        self.assertEqual(rebuilt, site)
        with self.assertRaises(ValueError):
            small_snapshot.validate_site(HOST, site)
        self.calls.clear()
        _, result = cold_start.lookup(HOST, self.fetch, cms_maps=True)
        self.assertEqual(len(self.calls), 9)
        self.assertEqual(result["basis"], "home-and-map")
        self.assertEqual(result["estimate"], change["prediction"]["estimate"])
        self.assertEqual(
            result["mapSensitivity"]["homepageEstimate"], old["prediction"]["estimate"]
        )

    def test_robots_entry_and_safe_fallback(self):
        self.files[ROOT + "robots.txt"] = (
            f"Sitemap: https://other.example/wp-sitemap.xml\n"
            f"Sitemap: {ROOT}arbitrary.xml\nSITEMAP: {ROOT}wp-sitemap.xml\n"
            f"Sitemap: {ROOT}sitemap_index.xml"
        ).encode()
        self.files[ROOT + "wp-sitemap.xml"] = index(
            ROOT + "wp-sitemap-posts-post-1.xml", ROOT + "post-sitemap2.xml"
        )
        self.files[ROOT + "wp-sitemap-posts-post-1.xml"] = self.files[
            ROOT + "post-sitemap2.xml"
        ] = URLSET
        site = cold_start.collect(HOST, self.fetch, scope=Scope.CMS)["site"]
        self.assertEqual(self.calls[2], ROOT + "wp-sitemap.xml")
        self.assertEqual(len(self.calls), 5)
        self.assertEqual(site["map"]["pages"], 1)
        self.calls.clear()
        self.files[ROOT + "wp-sitemap.xml"] = b"<!doctype html><html/>"
        self.files[ROOT + "sitemap.xml"] = b"<html/>"
        self.assertIsNone(cold_start.collect(HOST, self.fetch, scope=Scope.CMS)["site"]["map"])
        self.assertEqual(self.calls[2:], [ROOT + "wp-sitemap.xml", ROOT + "sitemap.xml"])

    def test_unsafe_discovery_cannot_request_any_child(self):
        entry = ROOT + "sitemap.xml"
        for bad in [
            ROOT + "sitemaps/../posts-1.xml",
            ROOT + "sitemaps/%2e%2e/posts-1.xml",
            ROOT + "sitemaps/secret-1.xml",
            ROOT + "wp-admin/post-sitemap.xml",
            ROOT + "sitemaps/posts-1.xml?",
            ROOT + "sitemaps/posts-1.xml#",
            ROOT + "sitemaps/posts-1.xml?post=1",
            ROOT + "sitemaps/posts-1.xml#top",
            ROOT + "sitemaps/post\ns-1.xml",
            "https://user@journal.example/sitemaps/posts-1.xml",
            "http://journal.example/sitemaps/posts-1.xml",
            "https://journal.example:443/sitemap.xml",
            "https://other.example/sitemap.xml",
            entry,
        ]:
            with self.subTest(bad=bad):
                self.calls.clear()
                self.files[entry] = index(self.children[0], bad)
                record = cold_start.receipt(HOST, self.fetch, cms_maps=True)
                self.assertIsNone(record["site"]["map"])
                self.assertEqual(self.calls, [ROOT + "robots.txt", ROOT, entry])
        with self.assertRaises(ValueError):
            read_maps(HOST, ROOT + "admin/export.xml", self.fetch, scope=Scope.CMS)

    def test_forbidden_nested_missing_or_oversized_map_discards_entire_tree(self):
        last = sorted(self.children)[-1]
        self.files[ROOT + "robots.txt"] = b"User-agent: *\nDisallow: /sitemaps/tags"
        self.assertIsNone(cold_start.receipt(HOST, self.fetch, cms_maps=True)["site"]["map"])
        self.assertNotIn(last, self.calls)
        self.files[ROOT + "robots.txt"] = b""
        self.files[last] = index(self.children[0])
        self.assertIsNone(cold_start.receipt(HOST, self.fetch, cms_maps=True)["site"]["map"])

        def missing(url):
            if url == last:
                raise HTTPError(url, 404, "Missing", {}, None)
            return self.fetch(url)

        self.assertIsNone(cold_start.receipt(HOST, missing, cms_maps=True)["site"]["map"])
        with self.assertRaises(ValueError):
            parse_map(
                index(*(ROOT + f"sitemaps/posts-{i + 1}.xml" for i in range(9))),
                HOST,
                scope=Scope.CMS,
            )
        with self.assertRaisesRegex(ValueError, "combined size"):
            huge = URLSET + b" " * 3_000_000
            read_maps(
                HOST,
                ROOT + "sitemap.xml",
                lambda _: huge,
                initial=index(*self.children),
                scope=Scope.CMS,
            )

    def test_sensitivity_boundary_and_no_map(self):
        site = {"map": {"pages": 13}}
        primary = {"estimate": 9}
        for reduced, expected in (({"estimate": 5}, True), ({"estimate": 6}, False), (None, None)):
            with patch.object(cold_start, "forecast", return_value=reduced):
                self.assertIs(
                    cold_start.map_sensitivity(HOST, site, primary)["largeShift"], expected
                )
        self.assertIsNone(cold_start.map_sensitivity(HOST, {"map": None}, primary))
        self.assertEqual(cold_start.basis(None), "abstained")
        self.assertEqual(cold_start.basis({"sites": 5, "pages": 20}), "peer-center")
        self.assertEqual(cold_start.basis({"sites": 8, "pages": None}), "homepage")


class HomeCohortTest(unittest.TestCase):
    def test_release_can_verify_all_inputs_offline(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            self.assertEqual(
                cold_home.verify(),
                dict(
                    hosts=85,
                    groups=84,
                    basis={"homepage": 75, "abstained": 8, "peer-center": 2},
                    linkHints=13,
                    weakFilings=4,
                ),
            )
            self.assertEqual(
                cold_home.october(), {"month": "2026-10", "days": 31, "publisherPV": 1999}
            )

    def test_hidden_targets_changed_features_and_abstentions_rejected(self):
        entries = load_snapshot(cold_home.LOCK)["sites"]
        name = next(h for h, r in entries.items() if r["primary"])
        row = entries[name]
        for changed in (
            {**row, "actual": 1},
            {**row, "primary": None},
            {**row, "context": {**row["context"], "homeSha256": row["home"]["homeSha256"]}},
            {**row, "home": {**row["home"], "pageviews": 1}},
        ):
            with self.assertRaises(ValueError):
                cold_home.check_home(name, changed)
        other = next(h for h, r in entries.items() if r["primary"] is None)
        with self.assertRaises(ValueError):
            cold_home.check_home(other, {**entries[other], "primary": row["primary"]})

    def test_comparison_retains_missing_estimates_and_the_original_denominator(self):
        self.assertIsNone(cold_maps.contrast(None, 7)["shifted"])
        self.assertEqual(cold_maps.contrast(7, None)["both"], 7)
        self.assertEqual(cold_maps.contrast(9, 5)["shifted"], 7)
        self.assertEqual(cold_maps.contrast(9, 6)["shifted"], 9)
        replay = cold_maps.replay()["siteWithTransfer"]
        self.assertEqual((replay["comparable"], replay["largeShifts"]), (33, 16))
        self.assertEqual(
            [replay[name]["hits"] for name in ("primary", "both", "shifted")], [27, 25, 27]
        )
        self.assertEqual(replay["shifted"]["eligible"], 45)

    def test_prior_month_does_not_gain_a_forecast_or_change_identity(self):
        data = load_snapshot(cold_home.OCTOBER)
        reference = load_snapshot(STUDIES / "cold-publisher-01.json")["report"]
        for key, value in (
            ("month", "2026-11"),
            ("daily", {}),
            ("independentHost", True),
            ("providerTimeZone", "Asia/Shanghai"),
            ("pageviews", 2000),
            ("host", "example.org"),
        ):
            changed = deepcopy(data)
            changed[key] = value
            with self.assertRaises(ValueError):
                cold_home.check_earlier_month(changed, reference)
