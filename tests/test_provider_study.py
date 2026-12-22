import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from traffic_watch.provider_study import (
    DATA,
    compare_depth,
    implied,
    join,
    metrics,
    panels,
    paper_audit,
    paper_rows,
    summary,
    unpack,
)
from traffic_watch.signal_sources import load


class ProviderTest(unittest.TestCase):
    def test_inputs_must_be_observed_and_uncensored(self):
        self.assertEqual(unpack("3.1M"), 3_100_000)
        self.assertEqual(unpack("1,001"), 1001)
        self.assertEqual(unpack("2.34K"), 2340)
        for v in ["<5K", "N/A", "123K+", "0", "1,00", "--"]:
            with self.assertRaises(ValueError):
                unpack(v)
        self.assertIsNone(implied(dict(status="limit")))
        for row in [
            dict(status="limit", visits="10"),
            dict(status="ok", visits="100", pages="0.8"),
        ]:
            with self.assertRaises(ValueError):
                implied(row)
        self.assertEqual(metrics([5, 9, 9], [9, 5, 6])["hits"], 1)
        with self.assertRaises(ValueError):
            metrics([10, 20], [10, 0])

    def test_calibration_excludes_held_out_website_or_country(self):
        raw = load(DATA)["paper"]
        rows = paper_audit(raw)
        results = summary(rows, ["estimated", "other_sites", "other_countries"])
        self.assertEqual(results["estimated"]["hits"], 58)
        self.assertEqual(results["other_sites"]["hits"], 73)
        self.assertEqual(results["other_countries"]["hits"], 73)
        raw[0]["actual"] *= 1000
        self.assertEqual(rows[0]["other_sites"], paper_audit(raw)[0]["other_sites"])
        for r in raw:
            if r["country"] == raw[0]["country"]:
                r["actual"] *= 10
        self.assertEqual(rows[0]["other_countries"], paper_audit(raw)[0]["other_countries"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "changed.docx"
            path.write_bytes(b"untrusted")
            with self.assertRaises(ValueError):
                paper_rows(path)

    def test_scope_and_missing_reports(self):
        data = load(DATA)
        rows = join(data)
        self.assertEqual(len(rows), 44)
        self.assertEqual(
            sum(r["estimated"] is not None for r in rows if r["group"] == "chinese"), 2
        )
        missing = next(r for r in rows if r["host"] == "codewindy.github.io")
        self.assertIsNone(missing["project"])
        for field in ["url", "host", "sha256"]:
            bad = deepcopy(data)
            bad["reports"]["pilot"][0][field] = "wrong"
            with self.assertRaises(ValueError):
                join(bad)
        with self.assertRaises(ValueError):
            join(data | dict(month="2026-10"))

    def test_second_set_does_not_fit_the_first_set_adjustment(self):
        rows = join(load(DATA))
        reported, c = panels(rows)
        for row in rows:
            if row["group"] == "validation":
                row["actual"] *= 10
        replay, c2 = panels(rows)
        self.assertEqual(c, c2)
        for a, b in zip(reported, replay, strict=True):
            self.assertEqual(a["corrected"], b["corrected"])
            if a["estimated"] is None or a["project"] is None:
                self.assertIsNone(a["blend"])
            else:
                self.assertLessEqual(min(a["estimated"], a["project"]), a["blend"])
                self.assertLessEqual(a["blend"], max(a["estimated"], a["project"]))

    def test_public_only_uses_frozen_folds(self):
        signals = compare_depth()
        self.assertEqual(signals["direct"]["n"], 171)
        self.assertEqual(signals["direct"]["hits"], 144)
        self.assertEqual(signals["split"]["hits"], 141)
