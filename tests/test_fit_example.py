"""The public fitting code, run end to end on the made up example recording in fit/.

These need numpy and pandas (pip install "IndiaTradeCost[fit]") and are skipped without them.
"""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(HERE / "fit"))

try:
    import pandas as pd

    import example_books
    import fit_impact
    import fit_spread
    import make_calibration
except ImportError:  # numpy or pandas missing
    pd = None


@unittest.skipIf(pd is None, "the fit extra (numpy and pandas) is not installed")
class FitExample(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.folder.name)
        books, liquidity = example_books.build(seed=1)
        cls.books_frame, cls.liquidity_frame = books, liquidity
        books.to_csv(cls.dir / "books.csv", index=False)
        liquidity.to_csv(cls.dir / "liquidity.csv", index=False)
        cls.liq = fit_spread.liquidity_table(cls.dir / "liquidity.csv")
        cls.spread = fit_spread.run(fit_spread.read(cls.dir / "books.csv"), cls.liq)
        cls.impact, cls.windows = fit_impact.run(cls.dir / "books.csv", cls.liq, (1, 30), True)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def coef(self, result, key):
        return result["fits"]["open"]["spread"]["coef"][key]

    def test_the_spread_fit_finds_the_planted_exponents(self):
        self.assertAlmostEqual(self.coef(self.spread, "b_log_median_day"), -0.3, delta=0.02)
        self.assertAlmostEqual(self.coef(self.spread, "c_log_volatility"), 0.4, delta=0.03)

    def test_the_impact_fit_finds_the_planted_minute_coefficient(self):
        self.assertAlmostEqual(self.impact["fits"]["1"]["Y"], 0.8, delta=0.02)

    def test_books_stamped_in_utc_fit_the_same_as_in_ist(self):
        utc = self.books_frame.copy()
        utc["time"] = pd.to_datetime(utc["time"]).dt.tz_localize("Asia/Kolkata").dt.tz_convert("UTC")
        result = fit_spread.run(utc, self.liq)
        for w in ("open", "day"):
            self.assertEqual(result["fits"][w]["spread"]["coef"], self.spread["fits"][w]["spread"]["coef"], w)

    def test_a_day_split_across_files_matches_one_file(self):
        split = self.dir / "split"
        split.mkdir(exist_ok=True)
        b = self.books_frame
        hour = pd.to_datetime(b["time"]).dt.hour
        b[hour < 12].to_csv(split / "a-morning.csv", index=False)
        b[hour >= 12].to_csv(split / "b-afternoon.csv", index=False)
        result = fit_impact.run(split, self.liq, (1, 30))
        for m in ("1", "30"):
            self.assertEqual(result["fits"][m]["Y"], self.impact["fits"][m]["Y"], m)
            self.assertEqual(result["fits"][m]["windows"], self.impact["fits"][m]["windows"], m)

    def test_numeric_stock_codes_work(self):
        codes = {s: 500_000 + i for i, s in enumerate(sorted(self.liquidity_frame["symbol"]))}
        books = self.books_frame.assign(symbol=self.books_frame["symbol"].map(codes))
        liq = self.liquidity_frame.assign(symbol=self.liquidity_frame["symbol"].map(codes))
        books.to_csv(self.dir / "coded_books.csv", index=False)
        liq.to_csv(self.dir / "coded_liquidity.csv", index=False)
        coded = fit_spread.liquidity_table(self.dir / "coded_liquidity.csv")
        result = fit_impact.run(self.dir / "coded_books.csv", coded, (1, 30))
        self.assertEqual(result["fits"]["30"]["Y"], self.impact["fits"]["30"]["Y"])

    def test_the_day_by_day_fit_lists_every_day(self):
        days = fit_impact.by_day(self.windows, (30,))
        self.assertEqual(sorted(days), sorted(self.impact["days"]))

    def test_the_calibration_it_makes_is_one_the_package_uses(self):
        cal = make_calibration.build(self.spread, self.impact, {})
        path = self.dir / "calibration.json"
        path.write_text(json.dumps(cal, indent=1) + "\n")
        from indiatradecost import calibration, coefficient
        from indiatradecost.cli import main

        os.environ[calibration.ENV_VAR] = str(path)
        try:
            self.assertAlmostEqual(coefficient(30), self.impact["fits"]["30"]["Y"])
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["calibration"]), 0)
        finally:
            os.environ.pop(calibration.ENV_VAR, None)


if __name__ == "__main__":
    unittest.main()
