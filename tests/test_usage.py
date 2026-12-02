import unittest
from datetime import date
from src.usage import advance, UsageLimit


class UsageTests(unittest.TestCase):
    def test_daily_limit_survives_repeated_requests(self):
        state = advance({}, date(2026, 12, 2), daily=1)
        with self.assertRaises(UsageLimit):
            advance(state, date(2026, 12, 2), daily=1)

    def test_new_day_keeps_monthly_total(self):
        state = advance({}, date(2026, 12, 2), monthly=1)
        with self.assertRaises(UsageLimit):
            advance(state, date(2026, 12, 3), monthly=1)

    def test_new_month_resets_counts(self):
        state = advance({}, date(2026, 12, 2), monthly=1)
        result = advance(state, date(2027, 1, 1), monthly=1)
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["month"], "2027-01")
