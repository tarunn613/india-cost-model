"""Rates and ticks that changed over the years, for pricing a trade in the past.

A backtest should not charge today's rates in 2008. Two things moved enough to matter for a cash
equity backtest:

- the securities transaction tax on a delivery trade: 0.125% on each side from 1 Jun 2006 to
  30 Jun 2012, and 0.1% outside those dates;
- NSE's tick, the smallest price step: Rs 0.05 for every stock until 9 Jun 2024, then Rs 0.01
  below Rs 250 and Rs 0.05 above, and from 15 Apr 2025 a table that depends on the price.

How sure each piece is, plainly:

- The tick table from 15 Apr 2025 comes from NSE circular NSE/CMTR/67133 of 13 Mar 2025, which we
  read in full.
- The cut to Rs 0.01 below Rs 250 on 10 Jun 2024 comes from press and broker reports of NSE's
  circular, not from the circular itself.
- Rs 0.05 for every stock before 10 Jun 2024 is an inference. NSE's research paper No. 128 gives
  Rs 0.05 for March 2004, news reports give Rs 0.05 just before June 2024, and we found no change
  in between. We did not read every circular from those twenty years.
- The 2006 to 2012 tax dates are the ones our research has used. We have not checked them
  against the Finance Acts that set them.
- Before 1 Jun 2006 today's 0.1% is charged. The tax began on 1 Oct 2004, and any different rate
  it carried before June 2006 is not modelled.

Brokerage history is not covered, because it belongs to each broker. Pass your own `Broker` for
an older tariff. Check every date here before relying on it.
"""

from __future__ import annotations

from datetime import date, datetime

from .rates import RATES

STT_DELIVERY_NOW = RATES.stt_delivery
STT_DELIVERY_OLD = 0.00125
STT_OLD_FROM, STT_OLD_TO = date(2006, 6, 1), date(2012, 6, 30)

TICK_FINE_FROM = date(2024, 6, 10)
TICK_TABLE_FROM = date(2025, 4, 15)
TICK_TABLE = ((250.0, 0.01), (1000.0, 0.05), (5000.0, 0.10), (10000.0, 0.50), (20000.0, 1.0))
TICK_ABOVE_TABLE = 5.0
TICK_BEFORE_2024 = 0.05

SOURCES = {
    "tick_table_2025": (
        "NSE circular NSE/CMTR/67133 of 13 Mar 2025, revision in tick size, in force from "
        "15 Apr 2025: https://nsearchives.nseindia.com/content/circulars/CMTR67133.pdf"
    ),
    "tick_fine_2024": (
        "The cut to Rs 0.01 below Rs 250 from 10 Jun 2024, as reported by the press and by "
        "brokers' notices. Not read from NSE's circular itself."
    ),
    "tick_before_2024": (
        "Inferred: NSE Research Initiative paper No. 128 gives Rs 0.05 for every stock in "
        "March 2004, news reports give Rs 0.05 just before June 2024, and no change was found "
        "in between. https://nsearchives.nseindia.com/content/research/comppaper128.pdf"
    ),
    "stt_2006_2012": (
        "0.125% on each side of a delivery trade from 1 Jun 2006 to 30 Jun 2012, the dates our "
        "research has used. Not checked against the Finance Acts."
    ),
}


def as_date(when: date | datetime | str) -> date:
    """The calendar date of a date, a datetime (a pandas Timestamp included) or a string such as
    "2026-11-20", "2026-11-20T09:15" or "20261120"."""
    if isinstance(when, datetime):
        return when.date()
    if isinstance(when, date):
        return when
    text = str(when).strip()
    for parse in (
        date.fromisoformat,
        lambda s: datetime.fromisoformat(s).date(),
        lambda s: datetime.strptime(s, "%Y%m%d").date(),
    ):
        try:
            return parse(text)
        except ValueError:
            pass
    raise ValueError(f"not a date: {when!r}; write it like 2026-11-20")


def stt_delivery(when: date | str) -> float:
    """The delivery tax on each side at a date, as a share of the traded value."""
    d = as_date(when)
    return STT_DELIVERY_OLD if STT_OLD_FROM <= d <= STT_OLD_TO else STT_DELIVERY_NOW


def tick(price: float, when: date | str) -> float:
    """NSE's smallest price step in rupees, at a price and a date."""
    if not price > 0:
        raise ValueError("price must be above zero")
    d = as_date(when)
    if d < TICK_FINE_FROM:
        return TICK_BEFORE_2024
    if d < TICK_TABLE_FROM:
        return 0.01 if price < 250.0 else 0.05
    for bound, size in TICK_TABLE:
        if price < bound:
            return size
    return TICK_ABOVE_TABLE
