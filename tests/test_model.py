"""The three parts added together, and the environment variable that replaces the fits."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from indiatradecost import (
    ANGEL_ONE,
    NO_BROKERAGE,
    Stock,
    calibration,
    half_spread_share,
    impact_share,
    leg_cost,
    order,
    round_trip,
    round_trip_cost,
    stt_delivery,
)

LARGE = Stock(median_day=268.7e7, volatility=0.018, price=1_500.0)
DAY = "2026-11-20"


class TestLegCost(unittest.TestCase):
    def test_the_parts_add_up_to_the_total(self):
        c = leg_cost(LARGE, 2_00_000, "buy", when=DAY)
        self.assertAlmostEqual(c.total, c.charges.total + c.spread + c.impact)

    def test_each_part_is_the_one_from_its_own_module(self):
        value = 2_00_000
        c = leg_cost(LARGE, value, "buy", when=DAY)
        self.assertAlmostEqual(
            c.spread,
            value * half_spread_share(LARGE.median_day, LARGE.volatility, LARGE.price, when=DAY),
        )
        self.assertAlmostEqual(
            c.impact, value * impact_share(value, LARGE.median_day, LARGE.volatility)
        )

    def test_the_charges_are_the_published_ones(self):
        value = 2_00_000
        c = leg_cost(LARGE, value, "buy", when=DAY)
        self.assertAlmostEqual(c.charges.total, order("delivery", "buy", value, ANGEL_ONE).total)

    def test_an_older_trade_pays_the_tax_of_its_day(self):
        then = leg_cost(LARGE, 2_00_000, "buy", when="2009-01-05")
        now = leg_cost(LARGE, 2_00_000, "buy", when=DAY)
        self.assertGreater(then.charges.stt, now.charges.stt)
        self.assertAlmostEqual(then.charges.stt, 2_00_000 * stt_delivery("2009-01-05"))

    def test_nothing_traded_costs_nothing_but_still_answers(self):
        c = leg_cost(LARGE, 0, "buy", when=DAY)
        self.assertEqual(c.spread, 0.0)
        self.assertEqual(c.impact, 0.0)
        self.assertEqual(c.charges.total, 0.0)

    def test_a_bigger_order_pays_more_in_bps(self):
        small = leg_cost(LARGE, 2_00_000, "buy", when=DAY)
        big = leg_cost(LARGE, 2_00_00_000, "buy", when=DAY)
        self.assertGreater(big.bps(), small.bps())

    def test_impact_is_the_largest_part_of_a_very_big_order(self):
        from indiatradecost.impact import ExtrapolationWarning

        with self.assertWarns(ExtrapolationWarning):
            c = leg_cost(LARGE, 50_00_00_000, "buy", when=DAY)
        self.assertGreater(c.impact, c.charges.total)
        self.assertGreater(c.impact, c.spread)

    def test_charges_are_the_largest_part_of_a_small_order(self):
        c = leg_cost(LARGE, 10_000, "buy", when=DAY)
        self.assertGreater(c.charges.total, c.spread + c.impact)

    def test_futures_and_options_are_refused_here(self):
        for segment in ("futures", "options"):
            with self.assertRaises(ValueError) as caught:
                leg_cost(LARGE, 2_00_000, "buy", when=DAY, segment=segment)
            self.assertIn("cash equity only", str(caught.exception))

    def test_a_negative_order_is_refused(self):
        with self.assertRaises(ValueError):
            leg_cost(LARGE, -1, "buy", when=DAY)


class TestRoundTrip(unittest.TestCase):
    def test_it_is_the_buy_plus_the_sell(self):
        buy = leg_cost(LARGE, 2_00_000, "buy", when=DAY)
        sell = leg_cost(LARGE, 2_00_000, "sell", when=DAY)
        both = round_trip_cost(LARGE, 2_00_000, when=DAY)
        self.assertAlmostEqual(both.total, buy.total + sell.total)

    def test_its_bps_are_of_one_side(self):
        both = round_trip_cost(LARGE, 2_00_000, when=DAY)
        self.assertAlmostEqual(both.bps(), both.total / 2_00_000 * 1e4)

    def test_the_charges_match_the_charges_only_round_trip(self):
        value = 1_50_000
        both = round_trip_cost(LARGE, value, when=DAY)
        self.assertAlmostEqual(
            both.charges.total, round_trip("delivery", value, value, ANGEL_ONE).total
        )

    def test_it_costs_more_than_charges_alone(self):
        value = 1_50_000
        both = round_trip_cost(LARGE, value, when=DAY)
        self.assertGreater(both.bps(), round_trip("delivery", value, value, ANGEL_ONE).bps(value))

    def test_a_sale_on_another_day_and_at_another_size(self):
        both = round_trip_cost(
            LARGE, 2_00_000, when="2026-11-20", sell_when="2026-11-27", sell_value=2_10_000
        )
        self.assertAlmostEqual(both.value, 2_00_000)
        self.assertGreater(both.total, 0)

    def test_without_brokerage_it_is_cheaper(self):
        value = 2_00_000
        with_broker = round_trip_cost(LARGE, value, when=DAY, broker=ANGEL_ONE)
        without = round_trip_cost(LARGE, value, when=DAY, broker=NO_BROKERAGE)
        self.assertLess(without.total, with_broker.total)
        self.assertAlmostEqual(without.spread, with_broker.spread)

    def test_costs_add_up_with_plus_and_sum(self):
        one = leg_cost(LARGE, 1_00_000, "buy", when=DAY)
        two = leg_cost(LARGE, 1_00_000, "sell", when=DAY)
        self.assertAlmostEqual(sum([one, two]).total, (one + two).total)

    def test_as_dict_carries_every_part(self):
        d = round_trip_cost(LARGE, 2_00_000, when=DAY).as_dict()
        for key in ("charges", "spread", "impact", "total", "bps", "charge_stt", "charge_gst"):
            self.assertIn(key, d)


class TestYourOwnCalibration(unittest.TestCase):
    def test_the_environment_variable_replaces_the_fits(self):
        own = json.loads(json.dumps(calibration.calibration_file()))
        shipped = own["impact"]["minutes"]["30"]["Y"]
        own["impact"]["minutes"]["30"]["Y"] = 2.0
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "mine.json"
            path.write_text(json.dumps(own))
            before = impact_share(1_00_000, LARGE.median_day, LARGE.volatility)
            os.environ[calibration.ENV_VAR] = str(path)
            try:
                after = impact_share(1_00_000, LARGE.median_day, LARGE.volatility)
            finally:
                del os.environ[calibration.ENV_VAR]
            self.assertGreater(after, before)
            self.assertAlmostEqual(after, before * 2.0 / shipped, places=6)
        self.assertAlmostEqual(impact_share(1_00_000, LARGE.median_day, LARGE.volatility), before)

    def test_a_missing_file_says_so(self):
        os.environ[calibration.ENV_VAR] = "/no/such/calibration.json"
        try:
            with self.assertRaises(FileNotFoundError):
                calibration.calibration_file()
        finally:
            del os.environ[calibration.ENV_VAR]


if __name__ == "__main__":
    unittest.main()
