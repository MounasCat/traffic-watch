"""The second set of public leads must remain unscored and reproducible."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from traffic_watch import cold_fresh, cold_pairs


class LaterLeadTests(unittest.TestCase):
    def test_frozen_sites_and_missing_point(self):
        rows = cold_fresh.verify_captures()
        self.assertEqual(len(rows), 5)
        self.assertEqual(sum(bool(r["primary"]) for r in rows.values()), 4)
        self.assertIsNone(rows["wyz.sakura-v.cn"]["primary"])
        self.assertEqual(rows["www.aiheadn.cn"]["primary"]["estimate"], 880)
        self.assertNotIn("05", cold_pairs.BATCHES)

    def test_library_peer_center_does_not_replace_an_abstention(self):
        control = cold_fresh.verify_controls()
        self.assertEqual(len(control), 3)
        self.assertEqual(sum(bool(r["primary"]) for r in control.values()), 1)
        self.assertIsNone(control["www.gzhzlib.cn"]["primary"])
        self.assertNotIn("06", cold_pairs.BATCHES)

    def test_changed_record_does_not_score(self):
        with TemporaryDirectory() as tmp:
            with patch.object(cold_fresh, "STUDIES", Path(tmp)):
                for key in cold_fresh.DIGESTS:
                    kind, batch = key.split("-")
                    (Path(tmp) / f"cold-{key}.json").write_bytes(b"{}")
                    with self.assertRaisesRegex(ValueError, "records have changed"):
                        cold_fresh.pinned(kind, batch)

    def test_no_report_before_capture(self):
        with patch.object(cold_fresh, "COMMITTED", "2026-11-30T00:00:00+00:00"):
            with self.assertRaisesRegex(ValueError, "after prediction lock"):
                cold_fresh.verify_captures()
