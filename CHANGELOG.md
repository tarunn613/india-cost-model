# Changelog

## 0.2.1

No fitted number changed. These fixes come from an independent review of 0.2.0.

**Wrong results, now right**

- `leg_cost` and `round_trip_cost` honour your own `Rates`. They used to replace your delivery
  tax with the dated one, which still applies with the default rates.
- `fit_spread.py` converts times that carry a zone to IST, as `fit/README.md` always said. Books
  stamped in UTC used to be windowed on the UTC clock.
- `fit_impact.py` gathers a day split across several files, and accepts numeric stock codes.
- A calibration file's own default window is used, so a file without a 30 minute fit works.
- `impact_share` refuses a volatility written as a percentage, and a negative or missing `y`.
- Changing a fit read from the package no longer changes later results.

**Crashes, now messages or results**

- A trade date given as a `datetime` or pandas `Timestamp`, or written 20261120 on Python 3.10.
- An order worth nothing costs nothing in every function, and its basis points are 0. `order()`
  used to charge the flat brokerage on it, and `trade 0` now gives a message.
- An unreadable or incomplete calibration file gives a message, not a traceback.
- Every command accepts amounts such as 2L and 1.5cr.

**Wording that went too far**

- The impact rule is no longer called cautious. Against the recorded moves it charges too much
  for small orders and up to 14% too little for the largest in the sample, and an
  `ExtrapolationWarning` now marks orders past a tenth of the median day.
- Only the delivery tax and the tick are dated. The README now says which charges stay at
  today's rates for an older trade.
- The depository charge is described as Angel One gives it, without saying how two sales of one
  stock on a day are charged. 0.2.0 said a second sale is charged again, which its page does not
  say.
- NSE's IPFT levy is charged on NSE orders only.
- The median day is NSE turnover alone. Y's standard error from the day to day spread is stated
  beside the published one, and `fit_impact.py --by-day` reproduces the day by day figures.
- Smaller corrections: no public model of spread and impact is claimed not to exist, the
  calibration command's output, the reason small orders cost more, the PRS citation, and the
  citation file's claim of exact rebuilding, which holds on our recording.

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
