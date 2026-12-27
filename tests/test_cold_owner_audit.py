"""Fictional submissions exercise the local review process without network access."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from traffic_watch import cold_owner_audit as audit


def calendar(daily=None, total=None):
    values = [30] * len(audit.DAYS) if daily is None else daily
    lines = ["date,pv"]
    for day, pv in zip(audit.DAYS, values, strict=True):
        lines.append(f"{day},{pv}")
    lines.append(f"{audit.MONTH},{sum(values) if total is None else total}")
    return "\r\n".join(lines) + "\r\n"


class OwnerReviewTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.approvals = self.root / audit.MANUAL
        self.report = self.root / "one.example.org.csv"

    def test_empty_invitations_are_not_a_zero_hit_rate(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError):
            result = audit.audit(self.root)
        self.assertEqual(result["invitations"], 177)
        self.assertEqual(result["missing"], 177)
        self.assertIsNone(result["scoresByManualReview"])

    def test_homepage_scores_use_only_the_preselected_group(self):
        kept = dict(host="one.example.org", actual=500, estimate=900)
        skipped = dict(host="two.example.net", actual=600, estimate=600)
        with patch.object(
            audit.cold_homepage_study, "linked_estimates", return_value={kept["host"]: 899}
        ):
            self.assertIsNone(audit.homepage_comparison([skipped]))
            scores = audit.homepage_comparison([kept, skipped])
        self.assertEqual(scores["v37"]["eligible"], 1)
        self.assertEqual(scores["v37"]["hits"], 0)
        self.assertEqual(scores["homeLinks"]["hits"], 1)
        self.assertNotIn("example", json.dumps(scores))

    def test_prior_estimates_cannot_be_replaced(self):
        with patch.object(audit, "OWNER_SHA", "0" * 64), self.assertRaises(ValueError):
            audit.audit(self.root)

    def test_all_models_get_the_same_denominator(self):
        point = dict(estimate=500, low=50, high=1500)
        row = dict(v37=point, v38=dict(point, estimate=501), v40=dict(point, estimate=900))
        blank = dict.fromkeys(row)
        cases = {"one.example.org": row, "two.example.net": blank}
        for name in cases:
            (self.root / f"{name}.csv").write_bytes(calendar().encode("utf-8-sig"))
        with patch.object(audit, "ledger", return_value=cases):
            report = audit.audit(self.root)
            self.assertEqual(report["unreviewed"], 2)
            self.assertIsNone(report["scoresByManualReview"])
            self.approvals.write_text("host,publisher\none.example.org,1\ntwo.example.net,2\n")
            report = audit.audit(self.root)
            self.assertNotIn("example", json.dumps(report))
            scores = report["scoresByManualReview"]
            for model in scores.values():
                self.assertEqual(model["eligible"], 2)
                self.assertEqual(model["count"], 1)
            self.assertEqual(scores["v37"]["hits"], 0)  # 900 / 500 = 1.8
            self.assertEqual(scores["v38"]["hits"], 1)
            self.assertEqual(scores["v40"]["hits"], 1)
            self.approvals.write_text("host,publisher\none.example.org,1\ntwo.example.net,1\n")
            with self.assertRaises(ValueError):
                audit.audit(self.root)

    def test_zeros_and_aliases(self):
        cases = {"one.example.org": {}, "two.example.org": {}}
        with patch.object(audit, "ledger", return_value=cases):
            self.report.write_text(calendar([0] + [35] * 29))
            (self.root / "two.example.org.csv").write_text(calendar([0] * 30))
            report = audit.audit(self.root)
            self.assertEqual((report["zeroDays"], report["zeroTotal"]), (1, 1))
            self.assertIsNone(report["scoresByManualReview"])
            self.approvals.write_text("host,publisher\none.example.org,1\ntwo.example.org,2\n")
            with self.assertRaises(ValueError):
                audit.audit(self.root)

    def test_reject_bad_counts_and_do_not_echo_inputs(self):
        for content in (
            calendar(total=899),
            calendar().replace("-11-03,", "-11-01,"),
            calendar().replace(",30", ",=30"),
            calendar().replace(",30", ",-1"),
            calendar().replace(",30", ",3,0"),
            calendar().replace("2026-11,", "2026-10,"),
            "x" * 8193,
        ):
            self.report.write_text(content)
            with self.assertRaises(ValueError):
                audit.reconcile(self.report)
        with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()) as out:
            with self.assertRaises(SystemExit):
                audit.main([str(self.root)])
        self.assertNotIn("example", err.getvalue())
        self.assertNotIn(str(self.root), err.getvalue())
        self.assertEqual(out.getvalue(), "")
