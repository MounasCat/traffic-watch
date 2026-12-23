"""Synthetic calendar and attribution checks, independent of the publisher's traffic values."""

from decimal import Decimal
from unittest import TestCase, main
from unittest.mock import patch

from traffic_watch.zonetech import (
    CALENDAR,
    METRIC,
    SOURCES,
    digest,
    public_result,
    rows_for_report,
    url,
    validate,
)


class DailyRevisionTest(TestCase):
    def setUp(self):
        self.rows = [{"date": d, METRIC: 13} for d in CALENDAR]
        self.pairs = [[d, 13] for d in CALENDAR]
        self.snapshots = {d: [[k, 13] for k in CALENDAR] for d in SOURCES}

    def test_valid(self):
        self.assertEqual(rows_for_report("sample", list(reversed(self.rows))), self.pairs)
        with patch("traffic_watch.zonetech.DIGEST", digest(self.pairs)):
            data = public_result(self.snapshots)
        self.assertEqual(data["months"]["2026-11"][METRIC], 30 * 13)
        self.assertEqual(data["months"]["2026-10"][METRIC], 31 * 13)

    def test_duplicates(self):
        with self.assertRaises(ValueError):
            rows_for_report("sample", self.rows + [self.rows[0]])

    def test_missing(self):
        with self.assertRaises(ValueError):
            rows_for_report("sample", self.rows[1:])

    def test_bool_zero_or_non_integer(self):
        for value in [True, False, 0, -3, 2.1]:
            self.rows[45][METRIC] = value
            with self.assertRaises(ValueError):
                rows_for_report("sample", self.rows)

    def test_exact_decimal_notation(self):
        self.rows[45][METRIC] = Decimal("13.0")
        self.assertEqual(rows_for_report("sample", self.rows), self.pairs)

    def test_fractional_integers_are_never_rounded(self):
        for value in ["13.000000000000000001", "1.2", "NaN", "Infinity"]:
            self.rows[45][METRIC] = Decimal(value)
            with self.assertRaises(ValueError):
                rows_for_report("sample", self.rows)

    def test_revision_changed(self):
        self.snapshots["2026-12-15"][25][1] += 1
        with patch("traffic_watch.zonetech.DIGEST", digest(self.pairs)):
            with self.assertRaises(ValueError):
                validate(self.snapshots)

    def test_unpinned_report(self):
        with self.assertRaises(ValueError):
            url("2026-12-01")

    def test_missing_revision(self):
        self.snapshots.pop("2026-12-15")
        with self.assertRaises(ValueError):
            validate(self.snapshots)


if __name__ == "__main__":
    main()
