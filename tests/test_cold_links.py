"""No private GitHub results or failed searches can be scored as zero demand."""

import json
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from traffic_watch import cold_cadence, cold_homepage_study, cold_links, url_only


def file(owner, path="README.md", link="https://sample.example.org/guide"):
    return {
        "repository": {"private": False, "owner": {"login": owner}},
        "path": path,
        "text_matches": [{"fragment": link}],
    }


def search(*files):
    return dict(incomplete_results=False, items=list(files), total_count=len(files))


class PublicLinkTests(unittest.TestCase):
    host = "sample.example.org"

    @staticmethod
    def fetch(url):
        if url.endswith("robots.txt"):
            return b"User-agent: *\nAllow: /"
        if url.endswith(".xml"):
            return b"<html>Not found</html>"
        return b"<html><body><a href='/archive/'>Archive</a><a href='/post'>Post</a></body></html>"

    def test_account_exclusion_and_literal_hostname(self):
        response = search(
            file("first"),
            file("FIRST", "posts/second.md"),
            file("other"),
            file("other", "src/friends.yml"),
            file("third", "blogroll/list.md"),
            file("fourth", "src/version.js"),
            file("sample"),
            file("fifth", "config.yml"),
            file("sixth", link="https://sample.example.org.invalid/"),
        )
        triple = cold_links.extract(self.host, response)
        self.assertEqual(triple, [9, 3, 2])
        self.assertEqual(cold_links.count(triple), 1)

    def test_partial_or_private_is_different_from_zero(self):
        private = file("redacted")
        private["repository"]["private"] = True
        for obj in (
            search(private),
            {**search(), "incomplete_results": True},
            {**search(), "total_count": 1},
            search({**file("owner"), "text_matches": []}),
        ):
            with self.assertRaises(ValueError):
                cold_links.extract(self.host, obj)
        self.assertEqual(cold_links.extract(self.host, search()), [0, 0, 0])
        for triple in ([0, 0, True], [10, 1, 2], [101, 1, 0], [5, 6, 1]):
            with self.assertRaises(ValueError):
                cold_links.count(triple)

    @patch("traffic_watch.cold_links.subprocess.run")
    def test_external_calls_require_opt_in_and_a_supported_homepage(self, run):
        normal = url_only.estimate(self.host, fetch=self.fetch)
        self.assertNotIn("linkCheck", normal)
        for site in (
            {"map": {"pages": 4}, "home": {}},
            {"map": None, "home": {"links": 0}},
        ):
            result = cold_links.compare(self.host, site, {})
            self.assertEqual(result["status"], "not-applicable")
        run.assert_not_called()
        run.return_value = SimpleNamespace(stdout=json.dumps(search(file("someone"))).encode())
        point = url_only.estimate(self.host, fetch=self.fetch, github_links=True)
        self.assertEqual(point["estimate"], normal["estimate"])
        self.assertEqual(point["linkCheck"]["status"], "estimated")
        self.assertEqual(point["linkCheck"]["owners"], 1)
        self.assertNotIn("someone", json.dumps(point))
        run.assert_called_once()
        args = run.call_args.args[0]
        self.assertIn("github.com", args)
        self.assertIn("search/code", args)
        expected = 'q="https://sample.example.org" is:public -repo:MounasCat/traffic-watch'
        self.assertIn(expected, args)
        self.assertFalse(run.call_args.kwargs.get("shell", False))
        run.side_effect = subprocess.TimeoutExpired("gh", 25)
        failed = url_only.estimate(self.host, fetch=self.fetch, github_links=True)
        self.assertEqual(failed["estimate"], normal["estimate"])
        self.assertEqual(failed["linkCheck"]["status"], "unavailable")
        self.assertNotIn("estimate", failed["linkCheck"])

    def test_training_drops_the_whole_map(self):
        ctx = cold_cadence.HomeContext(roots=2, paths=3, recent_mass=1.5)
        a = cold_links.features([2.0, 4.0, 1.0, 2.0, 3.0], ctx, 2)
        b = cold_links.features([None, None, 1.0, 2.0, 3.0], ctx, 2)
        self.assertEqual(a, b)
        self.assertEqual(len(a), 4)

    def test_invitations_and_their_original_homepages_are_frozen(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            estimates = cold_homepage_study.linked_estimates()
        self.assertEqual(len(estimates), 112)
        self.assertTrue(all(type(v) is int and v > 0 for v in estimates.values()))
        with patch.object(cold_homepage_study, "LOCK_SHA", "0" * 64), self.assertRaises(ValueError):
            cold_homepage_study.linked_estimates()

    def test_masked_opportunities_and_missing_map_cases_stay_distinct(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            scores = cold_homepage_study.summarize(cold_homepage_study.replay())
        for split, expected in (("host", 20), ("source", 19)):
            for table in scores[split].values():
                self.assertEqual((table["eligible"], table["count"]), (45, 38))
            self.assertEqual(scores[split]["links100"]["hits"], expected)
        self.assertEqual(scores["host"]["v37"]["hits"], 14)
        self.assertEqual(scores["host"]["v40"]["hits"], 11)
        self.assertEqual(scores["filing"]["links100"]["hits"], 7)
        for table in scores["naturallyMissing"].values():
            self.assertEqual((table["eligible"], table["count"], table["hits"]), (6, 5, 3))
