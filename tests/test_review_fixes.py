"""Each fix from the independent review of 0.2.0. Run against 0.2.0, every test here fails
except two guards of behaviour 0.2.0 already had right: a date that is not a date is refused, and
the default rates still take the delivery tax of the trade's date. The pandas test runs only
where pandas is installed."""

import contextlib
import io
import json
import math
import os
import sys
import tempfile
import unittest
import warnings
from dataclasses import replace
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indiatradecost import (  # noqa: E402
    ANGEL_ONE,
    RATES,
    Charges,
    Stock,
    calibration,
    coefficient,
    impact_share,
    leg_cost,
    order,
    round_trip_cost,
    spread_bps,
)
from indiatradecost.cli import main  # noqa: E402
from indiatradecost.impact import ExtrapolationWarning  # noqa: E402

LARGE = Stock(median_day=268.7e7, volatility=0.018, price=1_500.0)
DAY = "2026-11-20"


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as stop:
            code = stop.code
    return code, out.getvalue(), err.getvalue()


class OwnFile:
    """Point the package at a calibration of your own for the length of a with block."""

    def __init__(self, data):
        self.data = data

    def __enter__(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.folder.name, "mine.json")
        with open(self.path, "w") as f:
            f.write(self.data if isinstance(self.data, str) else json.dumps(self.data))
        os.environ[calibration.ENV_VAR] = self.path
        return self.path

    def __exit__(self, *exc):
        os.environ.pop(calibration.ENV_VAR, None)
        self.folder.cleanup()


class YourOwnRates(unittest.TestCase):
    def test_leg_cost_keeps_your_delivery_tax(self):
        mine = replace(RATES, stt_delivery=0.002)
        self.assertAlmostEqual(leg_cost(LARGE, 2_00_000, "buy", when=DAY, rates=mine).charges.stt, 400.0)

    def test_round_trip_cost_keeps_your_delivery_tax(self):
        mine = replace(RATES, stt_delivery=0.002)
        self.assertAlmostEqual(round_trip_cost(LARGE, 2_00_000, when=DAY, rates=mine).charges.stt, 800.0)

    def test_the_default_rates_still_take_the_tax_of_the_date(self):
        self.assertAlmostEqual(leg_cost(LARGE, 2_00_000, "buy", when="2009-01-05").charges.stt, 250.0)


class Dates(unittest.TestCase):
    def test_a_datetime_works(self):
        a = leg_cost(LARGE, 2_00_000, "buy", when=datetime(2026, 11, 20, 9, 15))
        self.assertAlmostEqual(a.total, leg_cost(LARGE, 2_00_000, "buy", when=DAY).total)

    def test_strings_with_a_time_or_without_dashes_work(self):
        for when in ("2026-11-20T09:15", "20261120", " 2026-11-20 "):
            self.assertAlmostEqual(
                leg_cost(LARGE, 1_00_000, "buy", when=when).total,
                leg_cost(LARGE, 1_00_000, "buy", when=DAY).total,
                msg=when,
            )

    def test_a_pandas_timestamp_works(self):
        try:
            import pandas as pd
        except ImportError:
            self.skipTest("pandas is not installed")
        self.assertGreater(leg_cost(LARGE, 2_00_000, "buy", when=pd.Timestamp(DAY)).total, 0)

    def test_nonsense_is_refused_plainly(self):
        with self.assertRaises(ValueError):
            leg_cost(LARGE, 1_00_000, "buy", when="not a date")


class Nothing(unittest.TestCase):
    def test_an_order_of_nothing_costs_nothing_everywhere(self):
        self.assertEqual(order("delivery", "buy", 0, ANGEL_ONE).total, 0.0)
        c = leg_cost(LARGE, 0, "buy", when=DAY)
        self.assertEqual(c.bps(), 0.0)
        self.assertEqual(c.as_dict()["total"], 0.0)
        self.assertEqual(Charges().bps(0), 0.0)

    def test_bps_of_a_cost_on_nothing_is_refused_plainly(self):
        with self.assertRaises(ValueError):
            round_trip_cost(LARGE, 0, when=DAY, sell_value=1_00_000).bps()

    def test_inputs_are_checked_even_for_nothing(self):
        with self.assertRaises(ValueError):
            leg_cost(LARGE, 0, "nonsense", when=DAY)
        with self.assertRaises(ValueError):
            leg_cost(LARGE, 0, "buy", when="not a date")

    def test_trade_of_nothing_gives_a_message(self):
        code, _, err = run(
            "trade", "0", "--median-day", "268.7cr", "--volatility", "0.018", "--price", "1500"
        )
        self.assertEqual(code, 2)
        self.assertIn("above zero", err)


class ImpactInputs(unittest.TestCase):
    def test_a_percentage_volatility_is_refused(self):
        with self.assertRaises(ValueError):
            impact_share(1_00_000, 268.7e7, 1.8)

    def test_a_negative_or_missing_y_is_refused(self):
        for y in (-5.0, float("nan")):
            with self.assertRaises(ValueError, msg=str(y)):
                impact_share(1_00_000, 268.7e7, 0.018, y=y)

    def test_orders_past_a_tenth_of_a_day_warn(self):
        with self.assertWarns(ExtrapolationWarning):
            impact_share(0.2 * 268.7e7, 268.7e7, 0.018)
        with warnings.catch_warnings():
            warnings.simplefilter("error", ExtrapolationWarning)
            impact_share(0.05 * 268.7e7, 268.7e7, 0.018)


class Copies(unittest.TestCase):
    def test_changing_a_fit_you_read_changes_nothing(self):
        before = spread_bps(268.7e7, 0.018, 1500.0)
        calibration.spread_fit()["coef"]["a"] = 0.0
        calibration.calibration_file()["spread"]["open"]["coef"]["a"] = 0.0
        self.assertEqual(spread_bps(268.7e7, 0.018, 1500.0), before)


class YourOwnDefaultWindow(unittest.TestCase):
    def own(self):
        data = calibration.calibration_file()
        data["impact"]["minutes"].pop("30")
        data["impact"]["default_minutes"] = 15
        return data

    def test_the_files_own_default_is_used(self):
        with OwnFile(self.own()):
            self.assertEqual(calibration.default_minutes(), 15)
            self.assertAlmostEqual(coefficient(), coefficient(15))
            self.assertGreater(impact_share(1_00_000, 268.7e7, 0.018), 0)

    def test_the_command_line_uses_it_and_says_so(self):
        with OwnFile(self.own()):
            code, out, err = run("trade", "2L", "--median-day", "268.7cr", "--volatility", "0.018",
                                 "--price", "1500", "--date", DAY)
            self.assertEqual(code, 0, err)
            self.assertIn("15 minute window", out)
            code, out, _ = run("calibration")
            self.assertIn("The default window is 15 minutes.", out)


class BadFiles(unittest.TestCase):
    def test_a_missing_file_gives_a_message(self):
        os.environ[calibration.ENV_VAR] = "/no/such/file.json"
        try:
            code, _, err = run("calibration")
        finally:
            os.environ.pop(calibration.ENV_VAR, None)
        self.assertEqual(code, 2)
        self.assertIn("not a file", err)

    def test_bad_json_gives_a_message(self):
        with OwnFile("{ this is not json"):
            code, _, err = run("calibration")
        self.assertEqual(code, 2)
        self.assertIn("not a calibration file", err)

    def test_a_fit_without_its_standard_error_gives_a_message(self):
        data = calibration.calibration_file()
        del data["impact"]["minutes"]["30"]["se"]
        with OwnFile(data):
            code, _, err = run("calibration")
        self.assertEqual(code, 2)
        self.assertIn("standard error", err)

    def test_a_file_with_fewer_words_still_works(self):
        data = calibration.calibration_file()
        data.pop("measured_on")
        for fit in data["impact"]["minutes"].values():
            fit.pop("windows", None)
        with OwnFile(data):
            code, out, err = run("calibration")
            self.assertEqual(code, 0, err)
            code, out, err = run("trade", "2L", "--median-day", "268.7cr", "--volatility", "0.018",
                                 "--price", "1500", "--date", DAY)
            self.assertEqual(code, 0, err)
            self.assertIn("sessions the file does not list", out)


class CommandLine(unittest.TestCase):
    def test_every_command_takes_lakh_and_crore(self):
        _, a, _ = run("order", "delivery", "buy", "2L")
        _, b, _ = run("order", "delivery", "buy", "200000")
        self.assertEqual(a, b)
        code, _, _ = run("round-trip", "delivery", "1.5L", "1.5L")
        self.assertEqual(code, 0)
        code, _, _ = run("expiry", "0.1L", "--short")
        self.assertEqual(code, 0)

    def test_trade_says_which_rates_an_older_date_gets(self):
        _, out, _ = run("trade", "2L", "--median-day", "268.7cr", "--volatility", "0.018",
                        "--price", "1500", "--date", "2009-01-05")
        self.assertIn("today's published rates", out)
        self.assertIn("delivery tax in force on 2009-01-05", out)


class Levies(unittest.TestCase):
    def test_nses_levy_is_charged_on_nse_orders_only(self):
        self.assertEqual(order("options", "buy", 6_500, ANGEL_ONE, venue="BSE").ipft, 0.0)
        self.assertTrue(math.isclose(order("options", "buy", 6_500, ANGEL_ONE).ipft, 6_500 * RATES.ipft))


if __name__ == "__main__":
    unittest.main()
