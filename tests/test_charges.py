"""Worked examples, each checked by hand against the rates in rates.py and brokers.py."""

from __future__ import annotations

import doctest
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import indiatradecost  # noqa: E402
from indiatradecost import (  # noqa: E402
    ANGEL_ONE,
    NO_BROKERAGE,
    RATES,
    Broker,
    Charges,
    Fee,
    expiry,
    order,
    round_trip,
)


def load_tests(loader, tests, ignore):
    tests.addTests(doctest.DocTestSuite(indiatradecost))
    return tests


class DeliveryTest(unittest.TestCase):
    def test_buy_line_by_line(self):
        c = order("delivery", "buy", 150_000, ANGEL_ONE)
        self.assertAlmostEqual(c.brokerage, 20.0)  # 0.1% is Rs 150, capped at Rs 20
        self.assertAlmostEqual(c.stt, 150.0)  # 0.1%
        self.assertAlmostEqual(c.exchange, 4.60485)  # Rs 306.99 a crore
        self.assertAlmostEqual(c.ipft, 0.00015)  # Rs 0.01 a crore
        self.assertAlmostEqual(c.sebi, 0.15)  # Rs 10 a crore
        self.assertAlmostEqual(c.stamp, 22.5)  # 0.015% on the buy
        self.assertAlmostEqual(c.dp, 0.0)
        self.assertAlmostEqual(c.gst, 4.4559)  # 18% of 20 + 4.60485 + 0.00015 + 0.15
        self.assertAlmostEqual(c.total, 201.7109)

    def test_sell_adds_the_depository_charge(self):
        c = order("delivery", "sell", 150_000, ANGEL_ONE)
        self.assertAlmostEqual(c.stamp, 0.0)
        self.assertAlmostEqual(c.stt, 150.0)
        self.assertAlmostEqual(c.dp, 20.0)
        self.assertAlmostEqual(c.gst, 8.0559)  # 18% of 24.755 + 20
        self.assertAlmostEqual(c.total, 202.8109)

    def test_one_depository_debit_a_stock_a_day(self):
        c = order("delivery", "sell", 150_000, ANGEL_ONE, dp_debits=0)
        self.assertAlmostEqual(c.dp, 0.0)
        self.assertAlmostEqual(c.total, 202.8109 - 23.6)

    def test_round_trips_in_basis_points(self):
        # Rs 1 lakh, 1.5 lakh and 2 lakh on each side, as worked in our research notes.
        for value, delivery, intraday in [
            (100_000, 29.33, 8.27),
            (150_000, 26.97, 6.69),
            (200_000, 25.79, 5.91),
        ]:
            with self.subTest(value=value):
                d = round_trip("delivery", value, value, ANGEL_ONE)
                i = round_trip("intraday", value, value, ANGEL_ONE)
                self.assertEqual(round(d.bps(value), 2), delivery)
                self.assertEqual(round(i.bps(value), 2), intraday)

    def test_statutory_charges_alone(self):
        d = round_trip("delivery", 150_000, 150_000, NO_BROKERAGE)
        self.assertAlmostEqual(d.brokerage + d.dp, 0.0)
        self.assertAlmostEqual(d.total, 333.7218)  # STT 300, stamp 22.5, fees 9.51, GST 1.7118
        i = round_trip("intraday", 150_000, 150_000, NO_BROKERAGE)
        self.assertAlmostEqual(i.total, 53.2218)  # STT 37.5, stamp 4.5, fees 9.51, GST 1.7118


class BrokerageTest(unittest.TestCase):
    def test_minimum_share_and_cap(self):
        for value, fee in [(2_000, 5.0), (10_000, 10.0), (50_000, 20.0), (5_000_000, 20.0)]:
            with self.subTest(value=value):
                self.assertAlmostEqual(order("delivery", "buy", value, ANGEL_ONE).brokerage, fee)

    def test_flat_fee(self):
        self.assertEqual(Fee(flat=20.0)(1e9), 20.0)
        self.assertEqual(Fee()(1e9), 0.0)

    def test_a_custom_broker(self):
        zero_delivery = Broker(name="example", intraday=Fee(rate=0.0003, cap=20.0))
        self.assertAlmostEqual(order("delivery", "buy", 150_000, zero_delivery).brokerage, 0.0)
        self.assertAlmostEqual(order("intraday", "buy", 50_000, zero_delivery).brokerage, 15.0)


class FuturesTest(unittest.TestCase):
    def test_round_trip(self):
        buy = order("futures", "buy", 1_500_000, ANGEL_ONE)
        sell = order("futures", "sell", 1_500_000, ANGEL_ONE)
        self.assertAlmostEqual(buy.exchange, 27.4485)  # Rs 182.99 a crore
        self.assertAlmostEqual(buy.stamp, 30.0)  # 0.002% on the buy
        self.assertAlmostEqual(buy.stt, 0.0)
        self.assertAlmostEqual(sell.stt, 750.0)  # 0.05% on the sell
        self.assertAlmostEqual(buy.gst, 8.811)  # 18% of 20 + 27.4485 + 0.0015 + 1.5
        self.assertAlmostEqual(buy.total, 87.761)
        self.assertAlmostEqual(sell.total, 807.761)
        self.assertAlmostEqual((buy + sell).total, 895.522)


class OptionsTest(unittest.TestCase):
    def test_buy_one_lot(self):
        c = order("options", "buy", 65 * 100.0, ANGEL_ONE)  # 65 units at a premium of Rs 100
        self.assertAlmostEqual(c.exchange, 2.3094435)  # 0.0355299% of the premium
        self.assertAlmostEqual(c.stamp, 0.195)  # 0.003%
        self.assertAlmostEqual(c.stt, 0.0)
        self.assertAlmostEqual(c.gst, 4.016871)
        self.assertAlmostEqual(c.total, 26.527821)

    def test_sell_one_lot(self):
        c = order("options", "sell", 65 * 120.0, ANGEL_ONE)
        self.assertAlmostEqual(c.stt, 11.7)  # 0.15% of the premium
        self.assertAlmostEqual(c.total, 38.5793852)

    def test_bse_index_options(self):
        c = order("options", "buy", 10_000, ANGEL_ONE, venue="BSE")
        self.assertAlmostEqual(c.exchange, 3.25)  # 0.0325%

    def test_expiry(self):
        held = expiry(65 * 50.0, ANGEL_ONE, long=True)  # Rs 50 in the money, 65 units
        self.assertAlmostEqual(held.stt, 4.875)  # 0.15% of Rs 3,250
        self.assertAlmostEqual(held.total, 28.475)  # brokerage 20 and its GST 3.6
        self.assertAlmostEqual(expiry(65 * 50.0, ANGEL_ONE, long=False).total, 23.6)
        self.assertAlmostEqual(expiry(0.0, ANGEL_ONE, long=True).total, 23.6)
        self.assertAlmostEqual(expiry(0.0, NO_BROKERAGE, long=True).total, 0.0)


class InputTest(unittest.TestCase):
    def test_bad_inputs_raise(self):
        bad = [
            dict(segment="equity", side="buy", value=1.0),
            dict(segment="delivery", side="long", value=1.0),
            dict(segment="delivery", side="buy", value=-1.0),
            dict(segment="delivery", side="buy", value=float("nan")),
            dict(segment="delivery", side="buy", value=float("inf")),
        ]
        for kwargs in bad:
            with self.subTest(**kwargs), self.assertRaises(ValueError):
                order(broker=ANGEL_ONE, **kwargs)
        with self.assertRaises(ValueError):
            order("futures", "buy", 1.0, ANGEL_ONE, venue="BSE")
        with self.assertRaises(ValueError):
            order("delivery", "sell", 1.0, ANGEL_ONE, dp_debits=-1)
        with self.assertRaises(ValueError):
            expiry(-1.0, ANGEL_ONE, long=True)

    def test_zero_value(self):
        # an order worth nothing is no order: no brokerage, no fee
        c = order("futures", "buy", 0.0, ANGEL_ONE)
        self.assertEqual(c.total, 0.0)
        self.assertEqual(c.bps(0.0), 0.0)


class ChargesTest(unittest.TestCase):
    def test_add_and_sum(self):
        a = Charges(brokerage=1.0, stt=2.0)
        b = Charges(stt=3.0, gst=0.5)
        self.assertEqual(a + b, Charges(brokerage=1.0, stt=5.0, gst=0.5))
        self.assertEqual(sum([a, b]), a + b)
        self.assertAlmostEqual((a + b).total, 6.5)
        self.assertEqual(
            set(a.as_dict()),
            {"brokerage", "stt", "exchange", "ipft", "sebi", "stamp", "dp", "gst", "total"},
        )

    def test_rates_for_another_period(self):
        older = replace(RATES, stt_futures_sell=0.0002)
        c = order("futures", "sell", 1_000_000, ANGEL_ONE, rates=older)
        self.assertAlmostEqual(c.stt, 200.0)


if __name__ == "__main__":
    unittest.main()
