"""The command line prints the same numbers as the library."""

from __future__ import annotations

import contextlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indiatradecost.cli import main  # noqa: E402


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as stop:
            code = stop.code
    return code, out.getvalue(), err.getvalue()


class CliTest(unittest.TestCase):
    def test_round_trip(self):
        code, out, _ = run("round-trip", "delivery", "150000", "150000")
        self.assertEqual(code, 0)
        self.assertIn("Total", out)
        self.assertIn("404.52", out)
        self.assertIn("26.97 bps", out)
        self.assertIn("Brokerage: Angel One", out)

    def test_order_with_statutory_charges_only(self):
        code, out, _ = run("order", "futures", "sell", "1500000", "--broker", "none")
        self.assertEqual(code, 0)
        self.assertIn("750.00", out)  # STT
        self.assertIn("statutory charges only", out)

    def test_expiry(self):
        code, out, _ = run("expiry", "3250")
        self.assertEqual(code, 0)
        self.assertIn("28.48", out)

    def test_the_command_calls_itself_by_its_own_name(self):
        code, out, _ = run("--help")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("usage: indiatradecost"), out[:60])
        code, _, err = run("order", "futures", "buy", "100", "--venue", "BSE")
        self.assertTrue(err.startswith("indiatradecost: "), err[:60])

    def test_bad_input(self):
        code, _, err = run("order", "futures", "buy", "100", "--venue", "BSE")
        self.assertEqual(code, 2)
        self.assertIn("index options only", err)
        code, _, _ = run("order", "equity", "buy", "100")
        self.assertEqual(code, 2)


class TradeTest(unittest.TestCase):
    ARGS = ("--median-day", "268.7cr", "--volatility", "0.018", "--price", "1500")

    def test_a_round_trip_matches_the_library(self):
        from indiatradecost import Stock, round_trip_cost

        code, out, _ = run("trade", "200000", *self.ARGS, "--date", "2026-11-20")
        self.assertEqual(code, 0)
        expected = round_trip_cost(Stock(268.7e7, 0.018, 1500.0), 200_000, when="2026-11-20")
        self.assertIn(f"{expected.total:,.2f}", out)
        self.assertIn(f"{expected.bps():.2f} bps", out)
        for label in ("Charges", "Spread", "Impact", "Total"):
            self.assertIn(label, out)

    def test_lakh_and_crore_are_understood(self):
        _, plain, _ = run("trade", "200000", *self.ARGS, "--date", "2026-11-20")
        _, short, _ = run("trade", "2L", *self.ARGS, "--date", "2026-11-20")
        self.assertEqual(plain, short)

    def test_one_leg(self):
        code, out, _ = run("trade", "2L", *self.ARGS, "--date", "2026-11-20", "--side", "buy")
        self.assertEqual(code, 0)
        self.assertIn("buy of Rs 200,000.00", out)

    def test_it_says_which_numbers_are_published_and_which_are_ours(self):
        _, out, _ = run("trade", "2L", *self.ARGS, "--date", "2026-11-20")
        self.assertIn("published rates", out)
        self.assertIn("our own fit", out)

    def test_volatility_as_a_percentage_is_refused(self):
        code, _, err = run(
            "trade", "2L", "--median-day", "268.7cr", "--volatility", "1.8", "--price", "1500"
        )
        self.assertEqual(code, 2)
        self.assertIn("percentage", err)

    def test_calibration_says_what_it_was_fitted_on(self):
        code, out, _ = run("calibration")
        self.assertEqual(code, 0)
        self.assertIn("2026-11-11 to 2026-11-20", out)
        self.assertIn("0.823", out)
        self.assertIn("not published", out)
        self.assertIn("CC BY 4.0", out)


if __name__ == "__main__":
    unittest.main()
