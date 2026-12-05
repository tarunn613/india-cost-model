# Changelog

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
