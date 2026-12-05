"""The whole cost of a trade: charges, the spread, and your own impact.

One leg of value rupees in a stock costs

    statutory charges at that order's own size, with the delivery tax of its date
  + value x half the fitted spread
  + value x the fitted impact of that size

The three parts behave differently, which is the point of keeping them apart. Charges fall as a
share of the order as it grows, steeply at first because the depository fee is flat, and settle
near the statutory rates once brokerage reaches its cap. The spread is a fixed share of whatever
you trade. Impact grows with the square root of the order, so it is nothing on a small order and
the largest part of a big one.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, replace
from datetime import date

from . import impact as impact_model
from . import spread as spread_model
from .brokers import ANGEL_ONE, Broker
from .charges import SIDES, Charges, _bps, order
from .history import as_date, stt_delivery
from .rates import RATES, Rates


@dataclass(frozen=True)
class Stock:
    """The three liquidity figures a stock needs, as of the day you trade.

    median_day is its median daily rupees traded on NSE over six months, volatility the standard
    deviation of its daily log returns over sixty sessions as a share, and price its price in
    rupees.
    """

    median_day: float
    volatility: float
    price: float


@dataclass(frozen=True)
class Cost:
    """What a trade costs, in rupees, split three ways."""

    value: float
    charges: Charges
    spread: float = 0.0
    impact: float = 0.0

    @property
    def total(self) -> float:
        return self.charges.total + self.spread + self.impact

    def bps(self, value: float | None = None) -> float:
        """The total in basis points of the traded value: 0 for nothing charged on nothing."""
        return _bps(self.total, self.value if value is None else value)

    def as_dict(self) -> dict[str, float]:
        out = {f"charge_{k}": v for k, v in asdict(self.charges).items()}
        out["charges"] = self.charges.total
        out["spread"] = self.spread
        out["impact"] = self.impact
        out["total"] = self.total
        out["bps"] = self.bps()
        return out

    def __add__(self, other: object) -> Cost:
        if not isinstance(other, Cost):
            return NotImplemented
        return Cost(
            value=self.value + other.value,
            charges=self.charges + other.charges,
            spread=self.spread + other.spread,
            impact=self.impact + other.impact,
        )

    def __radd__(self, other: object) -> Cost:
        return self if other == 0 else self.__add__(other)


def leg_cost(
    stock: Stock,
    value: float,
    side: str,
    *,
    when: date | str,
    broker: Broker = ANGEL_ONE,
    segment: str = "delivery",
    window: str = "open",
    minutes: int | None = None,
    y: float | None = None,
    rates: Rates = RATES,
    dp_debits: int = 1,
) -> Cost:
    """What one order of value rupees costs: charges, half the spread, and its impact.

    `when` dates the trade. It sets the tick, and with the default rates it sets the delivery
    tax too; every other rate is today's. Pass your own `rates` to charge exactly what they
    hold. `segment` is "delivery" or "intraday"; the spread and impact fits are cash equity
    only, so futures and options take their charges from `charges.order` and no slippage from
    here. `minutes` picks the impact window, by default the calibration's own. An order of
    nothing costs nothing, brokerage minimums included, because no order was placed.
    """
    if segment not in ("delivery", "intraday"):
        raise ValueError(
            "the fitted spread and impact cover cash equity only, so segment must be "
            f"delivery or intraday, not {segment!r}; use charges.order for futures and options"
        )
    if not math.isfinite(value) or value < 0:
        raise ValueError("value must be a finite number of rupees, zero or more")
    if side not in SIDES:
        raise ValueError(f"side must be buy or sell, not {side!r}")
    day = as_date(when)
    if value == 0:
        return Cost(value=0.0, charges=Charges())
    if rates is RATES:
        rates = replace(rates, stt_delivery=stt_delivery(day))
    c = order(segment, side, value, broker, rates=rates, dp_debits=dp_debits)
    half = spread_model.half_spread_share(
        stock.median_day, stock.volatility, stock.price, window=window, when=day
    )
    move = impact_model.impact_share(
        value, stock.median_day, stock.volatility, minutes=minutes, y=y
    )
    return Cost(value=value, charges=c, spread=value * half, impact=value * move)


def round_trip_cost(
    stock: Stock,
    value: float,
    *,
    when: date | str,
    sell_when: date | str | None = None,
    sell_value: float | None = None,
    **kw,
) -> Cost:
    """What a buy and a sell of value rupees each cost together.

    `sell_when` dates the sale when it falls on another date, and `sell_value` sets its size when
    it differs. The result's `bps` is of one side, so a round trip of 26 bps means 13 a leg.
    """
    out = leg_cost(stock, value, "buy", when=when, **kw)
    sell = leg_cost(
        stock,
        value if sell_value is None else sell_value,
        "sell",
        when=when if sell_when is None else sell_when,
        **kw,
    )
    both = out + sell
    return replace(both, value=value)
