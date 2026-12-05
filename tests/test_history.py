"""The rates and ticks that changed over the years."""

import unittest
from datetime import date

from india_cost_model import history


class TestStt(unittest.TestCase):
    def test_todays_rate(self):
        self.assertAlmostEqual(history.stt_delivery("2026-11-20"), 0.001)

    def test_the_higher_years(self):
        for day in ("2006-06-01", "2009-07-15", "2012-06-30"):
            self.assertAlmostEqual(history.stt_delivery(day), 0.00125, msg=day)

    def test_either_side_of_the_higher_years(self):
        self.assertAlmostEqual(history.stt_delivery("2006-05-31"), 0.001)
        self.assertAlmostEqual(history.stt_delivery("2012-07-01"), 0.001)

    def test_a_date_object_works_too(self):
        self.assertEqual(history.stt_delivery(date(2009, 1, 1)), history.stt_delivery("2009-01-01"))


class TestTick(unittest.TestCase):
    def test_five_paise_everywhere_before_june_2024(self):
        for price in (10.0, 100.0, 999.0, 50_000.0):
            self.assertAlmostEqual(history.tick(price, "2020-01-01"), 0.05, msg=str(price))

    def test_one_paise_for_cheap_stocks_from_june_2024(self):
        self.assertAlmostEqual(history.tick(100.0, "2024-06-10"), 0.01)
        self.assertAlmostEqual(history.tick(300.0, "2024-06-10"), 0.05)

    def test_the_price_table_from_april_2025(self):
        table = ((100.0, 0.01), (500.0, 0.05), (2_000.0, 0.10), (7_000.0, 0.50), (15_000.0, 1.0))
        for price, expected in table:
            self.assertAlmostEqual(history.tick(price, "2026-01-01"), expected, msg=str(price))
        self.assertAlmostEqual(history.tick(25_000.0, "2026-01-01"), 5.0)

    def test_a_price_must_be_above_zero(self):
        with self.assertRaises(ValueError):
            history.tick(0.0, "2026-01-01")


if __name__ == "__main__":
    unittest.main()
