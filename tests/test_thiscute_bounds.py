import json
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from traffic_watch import thiscute_bounds as study


class ThisCuteBoundsTests(unittest.TestCase):
    def setUp(self):
        self.prior = study.frozen("thiscute-prior")["observations"]
        self.evidence = study.frozen("thiscute-bounds")
        self.records = self.prior + self.evidence["afterLock"]

    def test_locked_offline_result(self):
        result = study.replay()
        self.assertEqual(result["verifiedCaptures"], 5)
        self.assertFalse(result["archiveVerifiedFromCache"])
        self.assertFalse(result["strictEligible"])
        self.assertIsNone(result["analyticsTimezone"])
        self.assertEqual(
            result["hostnameRoots"], ["thiscute.world", "writefor.fun", "ryan4yin.space"]
        )
        self.assertEqual(result["conditionalNovemberPV"], {"lower": 3749, "upper": 6662})
        self.assertEqual(result["structure"]["estimate"], 2538)
        self.assertLess(result["structure"]["bestFactor"], 1.8)
        self.assertGreater(result["structure"]["worstFactor"], 1.8)
        self.assertEqual(result["prior"]["estimate"], 6154)
        self.assertAlmostEqual(result["prior"]["worstFactor"], 6154 / 3749, places=6)
        self.assertEqual(result["priorCalculation"]["elapsedMinutes"], 57990)

    def test_archive_selection_and_cache_index(self):
        sources = dict(study.sources(self.evidence))
        self.assertEqual(len(sources), 27)
        archive = self.evidence["auditArchive"]
        selected = study.select_snapshots(archive)
        for row, pin in zip(selected, self.records, strict=True):
            self.assertEqual(sources[row["sha256"]], pin["url"])
        for invalid in (archive[:-1], archive[::-1], [archive[0], *archive]):
            with self.assertRaises(ValueError):
                study.select_snapshots(invalid)

    def test_published_before_cutoff_required(self):
        # Publisher clock is still in October. Commit occurred at midnight local time.
        self.prior[-1].update(
            capturedAt="2026-10-31T23:59UTC+08:00", committedUTC="2026-10-31T16:00:01Z"
        )
        with self.assertRaisesRegex(ValueError, "unavailable"):
            study.forecast(self.prior)
        for invalid in (self.records[:3], self.records[1:3]):
            with self.assertRaises(ValueError):
                study.forecast(invalid)

    def test_gap_and_positive_increment_required(self):
        first, last = self.prior
        short = dict(
            first, capturedAt="2026-10-27T00:00UTC+08:00", committedUTC="2026-10-26T16:00:01Z"
        )
        with self.assertRaisesRegex(ValueError, "gap"):
            study.forecast([short, last])
        with self.assertRaisesRegex(ValueError, "positive"):
            study.forecast([first, dict(last, cumulativePV=first["cumulativePV"])])

    def test_rounding_is_half_up(self):
        self.prior[0].update(
            capturedAt="2026-10-10T16:42UTC+08:00",
            committedUTC="2026-10-10T08:42:20Z",
            cumulativePV=100,
        )
        self.prior[1].update(cumulativePV=103)
        # Three views in twenty days become 4.5 in thirty days.
        self.assertEqual(study.forecast(self.prior)["normalizedForecastPV"], 5)

    def test_invalid_clocks_counts_and_brackets(self):
        mutations = [
            {"capturedAt": "2026-11-04T22:18UTC+09:00"},
            {"committedUTC": "2026-11-04T15:18:00Z"},
            {"committedUTC": "2026-11-04T14:17:59Z"},
            {"cumulativePV": True},
            {"cumulativePV": 0},
            {"cumulativePV": 430154},
            {"cumulativePV": 434796},
            {"cumulativePV": 431047.0},
            {"capturedAt": "2026-10-31T22:18UTC+08:00", "committedUTC": "2026-10-31T14:18:05Z"},
        ]
        for mutation in mutations:
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                study.bounds([*self.prior, dict(self.records[2], **mutation), *self.records[3:]])

    def test_offline_tamper_detected_before_parsing(self):
        with (
            patch.object(Path, "read_bytes", return_value=b"{}"),
            self.assertRaisesRegex(ValueError, "SHA-256"),
        ):
            study.replay()

    def test_cache_verifies_pv_only_and_detects_intermediate_resets(self):
        # Synthetic, hash-pinned payloads. An unselected middle reading may expose
        # a reset even when both selected endpoints increase.
        script = b"raise RuntimeError('never execute a published script')"
        data = self.evidence
        data["collector"].update(sha256=sha256(script).hexdigest(), blob=study.git_blob(script))
        data["auditArchive"] = []
        records = self.records[:3]
        raw_files = [script]
        for row in records:
            raw = json.dumps(
                {
                    "updateDate": row["capturedAt"],
                    "total": {"screenPageViews": row["cumulativePV"], "activeUsers": 3},
                    "trendingThisMonth": [{"screenPageViews": 999999}],
                }
            ).encode()
            raw_files.append(raw)
            row["sourceBlob"] = study.git_blob(raw)
            data["auditArchive"].append(
                {
                    "commit": row["commit"],
                    "committedUTC": row["committedUTC"],
                    "sha256": sha256(raw).hexdigest(),
                }
            )
        data["archiveSummary"] = {"count": 3, "unchanged": 0, "decreases": 0}
        endpoints = [records[0], records[2]]
        with patch.object(Path, "read_bytes", side_effect=raw_files):
            study.verify_cache(Path("cache"), data, endpoints)
        raw_files[2] = raw_files[2].replace(b"430155", b"420000")
        with (
            patch.object(Path, "read_bytes", side_effect=raw_files),
            self.assertRaisesRegex(ValueError, "SHA-256"),
        ):
            study.verify_cache(Path("cache"), data, endpoints)
        data["auditArchive"][1]["sha256"] = sha256(raw_files[2]).hexdigest()
        with (
            patch.object(Path, "read_bytes", side_effect=raw_files),
            self.assertRaisesRegex(ValueError, "decreased"),
        ):
            study.verify_cache(Path("cache"), data, endpoints)
