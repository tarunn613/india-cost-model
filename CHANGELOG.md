# Changelog

## 0.2.0

**Refit on more data.** The spread, depth and impact fits now rest on 17 sessions, from 11 Nov to
4 Dec 2026, against 8 before. The spread barely moved (R squared 0.76 at the open). Y at 30
minutes is 0.842 with a standard error of 0.022, against 0.823 and 0.032 on 8 sessions. Across
windows the shape check now reads a log log slope of 0.55 to 0.87, so the README calls the square
root rule an approximation that may understate the move for the largest orders.

**The fitting code is the code that produced the fits.** `fit/` now holds our own fitting code,
changed only to read plain files. Run on our recording, it rebuilds the shipped calibration file
byte for byte. In 0.1.0 it was a separate version of the method, which the README wrongly called
the code that produced the numbers.

**Fixes**

- `indiatradecost calibration` no longer fails on a calibration file made with `fit/`, and the
  command line no longer calls your own file "our own fit".
- The depository charge is described as Angel One's page gives it, Rs 20 per stock on each
  sale, not once a stock a day.
- BSE options: the README and rates say that 0.0325% is the Sensex and Bankex rate, and that
  Sensex 50 and stock options pay 0.005%, which the package does not separate.
- Every statutory rate checked again against Angel One's and Zerodha's charges pages on
  6 Dec 2026; none had changed.

## 0.1.0

The first public release.

**Published rates**

- Brokerage, securities transaction tax, exchange charges, the investor protection levy, the SEBI
  fee, stamp duty, GST and depository charges for NSE delivery, intraday and futures, and NSE and
  BSE index options, with option expiry. Rates in force from 1 Apr 2026, read between 22 Oct and
  1 Nov 2026, each with its source.
- Dated rules for backtests: the 0.125% delivery tax of 1 Jun 2006 to 30 Jun 2012, and NSE's tick
  history from before June 2024 to the price table of April 2025.

**Our own research**

- A spread and five level depth model, fitted on our own recording of the NSE order book over
  eight sessions, 11 to 20 Nov 2026, for 498 stocks.
- The square root impact rule, with its coefficient fitted on the same recording at windows of
  1 to 360 minutes, with standard errors.
- A combined cost of an order at its own size: charges, half the spread and impact.
- The fitting code, so the same fits can be run on your own recording.

**Licences**

- The code is MIT licensed. The fitted numbers are licensed under CC BY 4.0, with a credit line
  in `LICENSE-DATA.md` and inside the calibration file itself. `CITATION.cff` gives GitHub's
  "Cite this repository" button.
