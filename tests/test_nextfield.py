import json
import unittest

from traffic_watch import nextfield as v


class CounterTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(v.DATA.read_bytes())

    def test_snapshot(self):
        report = v.public_result(self.data)
        self.assertEqual(report["reportedDays"], 90)
        self.assertEqual(report["months"]["2026-10"]["days"], 31)
        self.assertEqual(report["months"]["2026-11"]["days"], 30)

    def test_daily_sum(self):
        self.data["total"] += 1
        with self.assertRaises(ValueError):
            v.validate(self.data, archived=False)

    def test_omitted(self):
        self.data["total"] -= self.data["daily"].pop("2026-10-03")
        with self.assertRaises(ValueError):
            v.validate(self.data, archived=False)

    def test_demo(self):
        with self.assertRaises(ValueError):
            v.parse(b'{"mode":"demo","range":365}')

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            v.parse(b'{"mode":"live","mode":"demo","range":365}')

    def test_changed_target(self):
        self.data["daily"]["2026-11-01"] += 1
        self.data["total"] += 1
        with self.assertRaises(ValueError):
            v.validate(self.data, archived=False)

    def test_changed_other_period(self):
        self.data["daily"]["2026-12-01"] += 1
        self.data["total"] += 1
        with self.assertRaises(ValueError):
            v.validate(self.data)
        self.assertEqual(len(v.validate(self.data, archived=False)), 61)

    def test_wrong_zone(self):
        self.data["timezone"] = "Asia/Shanghai"
        with self.assertRaises(ValueError):
            v.validate(self.data, archived=False)

    def test_count_types(self):
        self.data["daily"]["2026-10-15"] = True
        with self.assertRaises(ValueError):
            v.validate(self.data, archived=False)
