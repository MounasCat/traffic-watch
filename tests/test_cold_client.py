"""Verify that a standalone URL estimate uses no hidden analytics lookups."""

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from scripts.build_url_app import MODULES, build
from traffic_watch import cold_checks, cold_pairs, cold_product, cold_start, url_only
from traffic_watch.signal_sources import STUDIES
from traffic_watch.small_snapshot import load_snapshot


class URLClientTests(unittest.TestCase):
    host = "product.example.org"
    base = "https://product.example.org/"

    def setUp(self):
        self.fixtures = {
            self.base + "robots.txt": b"User-agent: *\nAllow: /",
            self.base: (
                "<html><head><title>下载工具</title></head>"
                "<body><a href='/install'>Install</a>"
                "<a href='https://status.example.com/'>Stats</a>"
                "<script>alert('ignore me')</script></body></html>"
            ).encode(),
            self.base + "sitemap.xml": (
                b"<urlset><url><loc>https://product.example.org/install</loc></url></urlset>"
            ),
        }

    def test_canonical_hint_never_changes_forecast_or_fetches_another_host(self):
        baseline = url_only.estimate(
            self.host, fetch=self.fixtures.__getitem__, activity_check=True
        )
        target = "www.product.example.org"
        tag = f"<link REL='alternate Canonical' HREF='https://{target}/'>"
        self.fixtures[self.base] = self.fixtures[self.base].replace(
            b"</head>", tag.encode() + b"</head>"
        )
        trace = []

        def fetch(url):
            trace.append(url)
            return self.fixtures[url]

        label, _ = cold_start.lookup(self.host, self.fixtures.__getitem__)
        self.assertIn("规范网址", label)
        candidate = url_only.estimate(self.host, fetch=fetch, activity_check=True)
        self.assertEqual(trace, list(self.fixtures))
        self.assertIn("规范网址", "\n".join(url_only.describe(candidate, False)))
        self.assertIn("canonical homepage", "\n".join(url_only.describe(candidate, True)))
        self.assertNotIn(target, json.dumps(candidate))
        self.assertIs(candidate.pop("canonicalHostMismatch"), True)
        self.assertEqual(candidate["warning"], "limited-navigation")
        for point in (baseline, candidate):
            point.pop("capturedAt")
            point.pop("homeSha256")
        self.assertEqual(candidate, baseline)

    def test_ambiguous_or_unsafe_canonical_links_do_not_set_a_flag(self):
        link = "<link rel='canonical' href='https://other.example.org/'>"
        for href in (
            "/",
            "//other.example.org",
            "other.example.org",
            "http://other.example.org",
            "https://product.EXAMPLE.ORG",
            "https://other.example.org/?token=x",
            "https://other.example.org/post",
            "https://user:secret@other.example.org/",
            "https://private.local",
            "https://127.0.0.1",
            "https://other.example.org/#",
        ):
            raw = f"<head><link rel='canonical' href='{href}'></head>".encode()
            with self.subTest(href=href):
                self.assertFalse(cold_start.canonical_mismatch(raw, self.host))
        for raw in (
            f"<body>{link}</body>",
            f"<head>{link}{link}</head>",
            f"<head><template>{link}</template></head>",
            f"<head><!-- {link} --></head>",
            f"<head>{link}<link rel='canonical'></head>",
            f"<head>{link.replace('canonical', 'noncanonical')}</head>",
        ):
            with self.subTest(raw=raw):
                self.assertFalse(cold_start.canonical_mismatch(raw.encode(), self.host))

    def test_product_experiment_uses_the_same_documents_and_keeps_the_primary(self):
        trace = []

        def fetch(url):
            trace.append(url)
            return self.fixtures[url]

        baseline = url_only.estimate(self.host, fetch=fetch)
        self.assertEqual(trace, list(self.fixtures))
        trace.clear()
        candidate = url_only.estimate(self.host, fetch=fetch, product_check=True)
        self.assertEqual(trace, list(self.fixtures))
        self.assertIn("产品站实验", "\n".join(url_only.describe(candidate, False)))
        self.assertIn("No independent accuracy", "\n".join(url_only.describe(candidate, True)))
        product = candidate.pop("productCheck")
        self.assertEqual(product["model"], "v40-product")
        self.assertEqual(product["sparseMaps"], 4)
        for record in (baseline, candidate):
            record.pop("capturedAt")
        self.assertEqual(candidate, baseline)
        self.fixtures[self.base] = b"<html><title>News</title><body>download</body></html>"
        page = url_only.estimate(self.host, fetch=fetch, product_check=True)
        self.assertNotIn("productCheck", page)
        with self.assertRaises(ValueError):
            cold_product.evidence(b"wrong capture", baseline)

    def test_activity_reuses_documents_and_never_changes_the_primary(self):
        trace = []

        def fetch(url):
            trace.append(url)
            return self.fixtures[url]

        baseline = url_only.estimate(self.host, fetch=fetch)
        trace.clear()
        alternate = url_only.estimate(self.host, fetch=fetch, activity_check=True)
        self.assertEqual(trace, list(self.fixtures))
        self.assertIn("V40 结构实验", "\n".join(url_only.describe(alternate, False)))
        self.assertIn("Independent accuracy", "\n".join(url_only.describe(alternate, True)))
        check = alternate.pop("activityCheck")
        self.assertEqual(check["model"], "v40-activity")
        self.assertLessEqual(check["low"], check["estimate"])
        self.assertLessEqual(check["estimate"], check["high"])
        for row in (alternate, baseline):
            row.pop("capturedAt")
        self.assertEqual(alternate, baseline)

    def test_two_precommitted_controls_and_an_explicitly_post_hoc_example(self):
        path = STUDIES / "cold-product-04.json"
        self.assertEqual(
            sha256(path.read_bytes()).hexdigest(),
            "bbae339e77b94cca57b1d7b9c423e5a9d2dbe5d0c17e7386ff898f5a4b808e1d",
        )
        frozen = load_snapshot(path)
        self.assertEqual(frozen["pairedSha256"], cold_pairs.BATCHES["04"])
        self.assertEqual(
            frozen["modelSha256"], sha256(Path(cold_product.__file__).read_bytes()).hexdigest()
        )
        locked = cold_pairs.locks()
        for host, row in frozen["sites"].items():
            site = locked[host]["site"]
            point = cold_product.forecast(host, site["home"], site["map"], row["purpose"])
            self.assertEqual(point, row["point"])
        host = "foldcraftlauncher.cn"
        site = locked[host]["site"]
        experiment = cold_product.forecast(host, site["home"], site["map"], True)
        self.assertEqual(experiment["estimate"], 2513)
        self.assertEqual(locked[host]["primary"]["estimate"], 101)
        self.assertNotIn(host, frozen["sites"])

    def test_export_creates_utf8_privately_and_refuses_overwrite(self):
        example = url_only.estimate(self.host, fetch=self.fixtures.__getitem__)
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(url_only, "estimate", return_value=example),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
            patch("socket.getaddrinfo", side_effect=AssertionError),
        ):
            path = Path(folder) / "local.json"
            args = [self.host, "--en", "--save-json", str(path)]
            url_only.main(args)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), example)
            path.write_text("preserve this file", encoding="utf-8")
            with self.assertRaises(SystemExit):
                url_only.main(args)
            self.assertEqual(path.read_text(encoding="utf-8"), "preserve this file")

    def test_public_links_require_an_explicit_full_option(self):
        with (
            patch.object(url_only, "estimate", return_value={}) as estimate,
            redirect_stderr(io.StringIO()),
            redirect_stdout(io.StringIO()),
        ):
            with self.assertRaises(SystemExit):
                url_only.main([self.host, "--g", "--json"])
            estimate.assert_not_called()
            url_only.main([self.host, "--github-links", "--json"])
            self.assertTrue(estimate.call_args.kwargs["github_links"])

    def test_literal_hostname_is_checked_before_any_fetch(self):
        for value in (
            "demo\nsite.cn",
            "demo\tsite.cn",
            "\x00demo.cn",
            "demo.cn?",
            "demo.cn/#",
            "-demo.cn",
            "a-.cn",
            "a" * 64 + ".cn",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                url_only.estimate(value, fetch=self.fail)
        self.assertEqual(url_only.homepage("HTTPS://DEMO-1.example.CN/"), "demo-1.example.cn")

    def test_cli_never_echoes_pasted_credentials(self):
        stream = io.StringIO()
        with (
            redirect_stderr(stream),
            self.assertRaises(SystemExit),
            patch("socket.getaddrinfo", side_effect=AssertionError),
        ):
            url_only.main(["https://user:topsecret@host.example.org/", "--en"])
        self.assertNotIn("topsecret", stream.getvalue())

    def test_standalone_zip_reproduces_a_receipt_outside_the_checkout(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "app.pyz"
            build(path)
            digest = sha256(path.read_bytes()).hexdigest()
            build(path)
            self.assertEqual(digest, sha256(path.read_bytes()).hexdigest())
            with ZipFile(path) as archive:
                names = set(archive.namelist())
                self.assertEqual(
                    {n for n in names if n.endswith(".py") and n != "__main__.py"},
                    {"traffic_watch/" + name + ".py" for name in MODULES},
                )
                self.assertEqual(
                    {n for n in names if not n.endswith((".py", ".md"))},
                    {
                        "LICENSE",
                        "traffic_watch/model/cold-reference.tsv",
                        "traffic_watch/model/cold-cadence.json",
                        "traffic_watch/model/cold-link-reference.json",
                    },
                )
                self.assertIsNone(archive.testzip())
            fixtures = {k: v.decode() for k, v in self.fixtures.items()}
            # -I ignores the checkout and PYTHONPATH. The estimator can only
            # come from the ZIP, third-party packages from this interpreter.
            code = """import sys,json
sys.path.insert(0,'app.pyz')
from traffic_watch.url_only import estimate
docs={k:v.encode() for k,v in json.load(sys.stdin).items()}
print(json.dumps(estimate("product.example.org",fetch=docs.__getitem__,product_check=True)))
"""
            output = subprocess.check_output(
                [sys.executable, "-I", "-c", code],
                cwd=folder,
                input=json.dumps(fixtures),
                text=True,
                timeout=45,
            )
            found = json.loads(output)
            expected = url_only.estimate(
                self.host, fetch=self.fixtures.__getitem__, product_check=True
            )
            for record in (found, expected):
                record.pop("capturedAt")
            self.assertEqual(found, expected)


class CheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.locked = cold_pairs.locks()
        cls.reports = load_snapshot(cold_checks.PUBLIC)

    def test_public_cases_are_not_eligible_private_trials(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            result = cold_checks.verify()
        portal = result["publicHost"]["primary"]
        self.assertEqual((portal["actual"], portal["estimate"]), (206215, 101))
        self.assertEqual(result["publicHost"]["challenger"]["estimate"], 80)
        self.assertEqual(result["plugin"]["pluginTotal"], 14761)
        self.assertIsNone(result["plugin"]["estimate"])
        self.assertEqual(len(result["unscored"]), 2)
        # One product point improved in hindsight, the other worsened.
        changes = {r["host"]: (r["original"], r["product"]) for r in result["retrospective"]}
        self.assertEqual(
            changes, {"foldcraftlauncher.cn": (101, 2513), "lilith.xtower.site": (6414, 1426)}
        )

    def test_host_scope_and_chronology_are_immutable(self):
        for change in (
            lambda r: r.update(domainPv=r["wholePropertyPv"]),
            lambda r: r.update(timeZone="Asia/Shanghai"),
            lambda r: r["daily"].pop("2026-11-30"),
            lambda r: r["observations"][0].update(receivedAt="2026-12-27T18:34:00Z"),
            lambda r: r["receipt"]["templates"][0].update(scriptSeen=10),
        ):
            report = deepcopy(self.reports["portal"])
            change(report)
            with self.assertRaises(ValueError):
                cold_checks.portal(report, self.locked)
        report = deepcopy(self.reports["publisher"])
        report["intervals"][1]["pv"] += 1
        with self.assertRaises(ValueError):
            cold_checks.publisher(report, self.locked)
