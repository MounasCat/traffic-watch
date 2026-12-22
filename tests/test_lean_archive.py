"""Offline scope, measurement and archive checks. No cached WARC files required."""

import base64
import gzip
import hashlib
import unittest
from unittest.mock import patch

from lxml import html

from traffic_watch import lean_archive as archive
from traffic_watch.signal_sources import load

PATH = "/les-membres/support/2-1-1/example-fr"
PUBLISHER = archive.ACPM + PATH
MONTH = "2026-09"
RANK = dict(month=MONTH, at="2026-10-10T01:02:03Z", url=archive.RANKING + "gp")
PROFILE = dict(RANK, url=PUBLISHER)
KNOWN = {PUBLISHER: dict(name="Example", sector="gp", domains=["example.fr"])}
TABLE = f"""
<h1>Classement unifié sites web Grand Public Septembre 2026</h1>
<table><tr><th></th><th></th><th></th><th>Visites Totales</th><th></th><th></th>
<th></th><th>Pages Vues Totales</th></tr>
<tr><td></td><td></td><td><a href="{PATH}">Example</a></td><td>4 000</td>
<td></td><td></td><td></td><td>9 100</td></tr></table>
"""
CARD = """
<span class="support-informations-card-domains-count">1</span>
<div id="support-informations-domains-list"><span>www.example.fr</span></div>
<table><tr><th>Période</th><th>Visites Totales</th><th></th><th></th>
<th></th><th>Pages Vues Totales</th></tr>
<tr><td>Septembre 2026</td><td>4000</td><td></td><td></td><td></td><td>9100</td></tr>
</table>
"""


class TestArchive(unittest.TestCase):
    def test_evidence_matches_export(self):
        panel = load(archive.ARCHIVE)
        known = archive.publishers()
        self.assertEqual(len(known), 171)
        allowed = {r["domains"][0] for r in known.values()} - set(panel["excluded"])
        rows = archive.load_rows()
        self.assertEqual(len(rows), 634)
        self.assertEqual({r["domain"] for r in rows}, allowed)
        self.assertEqual(len({(r["month"], r["domain"]) for r in rows}), len(rows))
        for row in rows:
            self.assertEqual(set(row), {"domain", "month", "pv", "verified"})
            self.assertIs(type(row["pv"]), int)
            self.assertGreater(row["pv"], 0)
            self.assertIs(type(row["verified"]), bool)
        evidence, rankings, excluded = set(), set(), set()
        for pin in panel["sources"]:
            self.assertRegex(pin["archive"], "^" + archive.WARC + "$")
            self.assertRegex(pin["sha256"], "^[0-9a-f]{64}$")
            self.assertGreater(pin["length"], 0)
            self.assertGreaterEqual(pin["offset"], 0)
            if "month" in pin:
                self.assertLess(pin["month"], pin["at"][:7])
            if pin["url"].startswith(archive.RANKING):
                rankings.add((pin["month"], pin["url"].removeprefix(archive.RANKING)))
            elif "month" in pin:
                evidence.add((pin["month"], known[pin["url"]]["domains"][0]))
            else:
                excluded.add(known[pin["url"]]["domains"][0])
        sectors = {r["domains"][0]: r["sector"] for r in known.values()}
        self.assertEqual(excluded, set(panel["excluded"]))
        self.assertEqual(rankings, {(r["month"], sectors[r["domain"]]) for r in rows})
        self.assertEqual(evidence, {(r["month"], r["domain"]) for r in rows if r["verified"]})
        self.assertEqual(len(evidence), 142)

    def test_publisher_identity_and_month_are_required(self):
        def parse(markup):
            return list(archive.ranking(html.fromstring(markup), RANK, KNOWN))

        self.assertEqual(parse(TABLE), [((MONTH, "example.fr"), (4000, 9100))])
        for change in (TABLE.replace("2-1-1", "3-1-1"), TABLE.replace("Example", "Other")):
            self.assertEqual(parse(change), [])
        for before in ("Septembre", "Grand Public", "Pages Vues Totales"):
            with self.assertRaises(ValueError):
                parse(TABLE.replace(before, "Other"))

    @patch.object(archive, "publishers", return_value=KNOWN)
    @patch.object(archive, "read_pin", return_value=html.fromstring(TABLE))
    def test_missing_profile_is_unverified_and_duplicates_are_rejected(self, _read, _publishers):
        rows, excluded = archive.rebuild([RANK])
        self.assertEqual(rows, [dict(domain="example.fr", month=MONTH, pv=9100, verified=False)])
        self.assertEqual(excluded, [])
        with self.assertRaisesRegex(ValueError, "Duplicate ranking"):
            archive.rebuild([RANK, RANK])

    @patch.object(archive, "publishers", return_value=KNOWN)
    def test_only_matched_monthly_domain_and_both_totals_verify(self, _):
        def replay(card):
            docs = [html.fromstring(TABLE), html.fromstring(card)]
            with patch.object(archive, "read_pin", side_effect=docs):
                return archive.rebuild([RANK, PROFILE])

        rows, excluded = replay(CARD)
        self.assertEqual(excluded, [])
        self.assertEqual(rows, [dict(domain="example.fr", month=MONTH, pv=9100, verified=True)])
        multi = CARD.replace(">1<", ">2<").replace("</div>", "<span>amp.example.fr</span></div>")
        self.assertEqual(replay(multi), ([], ["example.fr"]))
        for bad in ("4000", "9100", "Septembre", ">1<"):
            with self.assertRaises(ValueError):
                replay(CARD.replace(bad, "2"))

    def test_archive_bytes_and_metadata(self):
        body = b"<p>ok</p>"
        digest = base64.b32encode(hashlib.sha1(body).digest()).decode()
        full = b"HTTP/1.1 200 OK\r\n\r\n" + body
        header = (
            f"WARC/1.0\r\nWARC-Type: response\r\nWARC-Target-URI: {PUBLISHER}\r\n"
            f"WARC-Date: {PROFILE['at']}\r\nWARC-Record-ID: <urn:uuid:abc>\r\n"
            f"WARC-Payload-Digest: sha1:{digest}\r\nContent-Length: {len(full)}\r\n\r\n"
        )
        blob = gzip.compress(header.encode() + full + b"\r\n\r\n")
        pin = dict(
            PROFILE, sha256=hashlib.sha256(blob).hexdigest(), recordId="abc", length=len(blob)
        )
        self.assertEqual(archive.document(blob, pin).text_content(), "ok")
        for key in ("sha256", "url", "at", "recordId", "length"):
            with self.assertRaises(ValueError):
                archive.document(blob, {**pin, key: "wrong"})
