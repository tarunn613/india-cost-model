"""The fitted spread, the fitted depth and the square root impact rule."""

import math
import unittest

from indiatradecost import (
    calibration,
    coefficient,
    depth_rupees,
    half_spread_share,
    impact_share,
    spread_bps,
    spread_share,
    standard_error,
)

LARGE = {"median_day": 268.7e7, "volatility": 0.018, "price": 1_500.0}
SMALL = {"median_day": 59.1e7, "volatility": 0.030, "price": 300.0}


class TestSpread(unittest.TestCase):
    def test_a_thin_stock_has_a_wider_book(self):
        self.assertGreater(spread_bps(**SMALL), spread_bps(**LARGE))

    def test_the_fit_lands_near_the_measured_median(self):
        for row in calibration.by_group("open"):
            self.assertAlmostEqual(
                row["spread_bps_fitted"], row["spread_bps_measured"], delta=0.6, msg=row["group"]
            )

    def test_the_day_window_is_tighter_than_the_open(self):
        self.assertLess(spread_bps(**LARGE, window="day"), spread_bps(**LARGE, window="open"))

    def test_a_leg_pays_half_the_spread(self):
        whole = spread_share(**LARGE)
        self.assertAlmostEqual(half_spread_share(**LARGE), whole / 2)

    def test_the_tick_is_a_floor(self):
        # a cheap stock that trades a great deal: the fit would go below one tick
        thin = {"median_day": 1_000e7, "volatility": 0.009, "price": 12.0}
        floored = spread_share(**thin, when="2026-11-20")
        self.assertGreaterEqual(floored, 0.01 / 12.0)
        self.assertGreater(floored, spread_share(**thin))

    def test_depth_grows_with_the_stock(self):
        self.assertGreater(depth_rupees(**LARGE), depth_rupees(**SMALL))

    def test_a_bad_window_is_refused(self):
        with self.assertRaises(ValueError):
            spread_bps(**LARGE, window="afternoon")

    def test_volatility_as_a_percentage_is_refused(self):
        with self.assertRaises(ValueError) as caught:
            spread_bps(median_day=268.7e7, volatility=1.8, price=1_500.0)
        self.assertIn("percentage", str(caught.exception))

    def test_zero_and_negative_figures_are_refused(self):
        for bad in ({"median_day": 0.0}, {"volatility": -0.01}, {"price": 0.0}):
            with self.assertRaises(ValueError):
                spread_bps(**{**LARGE, **bad})


class TestImpact(unittest.TestCase):
    def test_four_times_the_order_doubles_the_move(self):
        one = impact_share(1_00_000, LARGE["median_day"], LARGE["volatility"])
        four = impact_share(4_00_000, LARGE["median_day"], LARGE["volatility"])
        self.assertAlmostEqual(four, one * 2, places=12)

    def test_nothing_traded_moves_nothing(self):
        self.assertEqual(impact_share(0, LARGE["median_day"], LARGE["volatility"]), 0.0)

    def test_the_formula_is_the_one_in_the_docstring(self):
        value, med, vol = 50_00_000, LARGE["median_day"], LARGE["volatility"]
        expected = coefficient(30) * vol * math.sqrt(value / med)
        self.assertAlmostEqual(impact_share(value, med, vol, minutes=30), expected)

    def test_your_own_coefficient_is_used_when_given(self):
        med, vol = LARGE["median_day"], LARGE["volatility"]
        self.assertAlmostEqual(
            impact_share(1_00_000, med, vol, y=1.0),
            impact_share(1_00_000, med, vol, y=0.5) * 2,
        )

    def test_the_coefficient_rises_with_the_window_to_an_hour(self):
        ladder = [coefficient(m) for m in (1, 5, 15, 30, 60)]
        self.assertEqual(ladder, sorted(ladder))

    def test_two_hours_stays_within_a_standard_error_of_one(self):
        self.assertLess(abs(coefficient(120) - coefficient(60)), standard_error(120))

    def test_every_window_has_a_standard_error(self):
        for minutes in calibration.fitted_minutes():
            self.assertGreater(standard_error(minutes), 0, msg=str(minutes))

    def test_an_unfitted_window_is_refused(self):
        with self.assertRaises(ValueError):
            coefficient(7)

    def test_a_negative_order_is_refused(self):
        with self.assertRaises(ValueError):
            impact_share(-1, LARGE["median_day"], LARGE["volatility"])


class TestCalibration(unittest.TestCase):
    def test_it_says_what_it_was_measured_on(self):
        m = calibration.measured_on()
        self.assertEqual(len(m["days"]), 17)
        self.assertEqual(m["venue"], "NSE")
        self.assertGreater(m["stocks_in_the_spread_fit"], 400)

    def test_the_fits_carry_their_standard_errors_and_fit(self):
        for window in calibration.WINDOWS:
            fit = calibration.spread_fit(window)
            self.assertEqual(set(fit["coef"]), set(fit["se"]))
            self.assertGreater(fit["r2"], 0.5)
            self.assertGreater(fit["n"], 400)

    def test_no_stock_is_named_anywhere_in_it(self):
        import re

        def strings(node):
            if isinstance(node, dict):
                for key, value in node.items():
                    yield str(key)
                    yield from strings(value)
            elif isinstance(node, list):
                for value in node:
                    yield from strings(value)
            elif isinstance(node, str):
                yield node

        found = set()
        for text in strings(calibration.calibration_file()):
            self.assertNotIn("symbol", text.lower())
            found |= set(re.findall(r"\b[A-Z][A-Z0-9&]{2,}\b", text))
        # the venue, and the brand in the licence's credit line
        self.assertEqual(found - {"NSE", "HERCULES"}, set(), "something shaped like a ticker")

    def test_the_numbers_carry_their_licence_and_credit(self):
        cal = calibration.calibration_file()
        self.assertTrue(cal["licence"].startswith("CC-BY-4.0"))
        self.assertIn("creativecommons.org/licenses/by/4.0", cal["licence"])
        self.assertIn("IndiaTradeCost", cal["credit"])
        self.assertIn("CC BY 4.0", cal["credit"])

    def test_the_groups_run_from_the_largest_down(self):
        days = [row["median_day_crore"] for row in calibration.by_group("open")]
        self.assertEqual(days, sorted(days, reverse=True))


if __name__ == "__main__":
    unittest.main()
