"""How wide the book is, from a stock's own liquidity.

The fit, by least squares over the recorded stocks:

    log(spread in bps) = a + b log(median day) + c log(volatility) + d log(price)

and the same form for the rupees resting on the book's five levels. A stock that trades more has
a tighter book, a more volatile one a wider book, so b comes out negative and c positive. At the
open the fit explains about three quarters of the variation across stocks.

The three figures a stock needs:

- `median_day`: its median daily rupees traded on NSE, over six months;
- `volatility`: the standard deviation of its daily log returns, over sixty sessions, as a share;
- `price`: its price in rupees.

Given a date, a fitted spread is never allowed below one tick, because the book cannot be
tighter than that; the cost model always passes the trade's date.
The cost model charges half the spread on each leg.
"""

from __future__ import annotations

import math
from datetime import date

from .calibration import _fit
from .history import tick


def spread_bps(median_day: float, volatility: float, price: float, window: str = "open") -> float:
    """The fitted spread in basis points of the price."""
    return _predict(_fit("spread", window)["coef"], median_day, volatility, price)


def depth_rupees(
    median_day: float, volatility: float, price: float, window: str = "open"
) -> float:
    """The fitted rupees resting on the five levels of one side of the book."""
    return _predict(_fit("depth", window)["coef"], median_day, volatility, price)


def spread_share(
    median_day: float,
    volatility: float,
    price: float,
    *,
    window: str = "open",
    when: date | str | None = None,
) -> float:
    """The fitted spread as a share of the price, floored at one tick.

    With a date, the floor is NSE's tick at that price on that date. Without one, there is no
    floor, so pass a date for anything historical.
    """
    share = spread_bps(median_day, volatility, price, window) / 1e4
    if when is None:
        return share
    return max(share, tick(price, when) / price)


def half_spread_share(
    median_day: float,
    volatility: float,
    price: float,
    *,
    window: str = "open",
    when: date | str | None = None,
) -> float:
    """What one leg pays in crossing the book, as a share of the price."""
    return spread_share(median_day, volatility, price, window=window, when=when) / 2


def _predict(coef: dict, median_day: float, volatility: float, price: float) -> float:
    _check(median_day, volatility, price)
    return math.exp(
        coef["a"]
        + coef["b_log_median_day"] * math.log(median_day)
        + coef["c_log_volatility"] * math.log(volatility)
        + coef["d_log_price"] * math.log(price)
    )


def _check(median_day: float, volatility: float, price: float) -> None:
    for name, v in (("median_day", median_day), ("volatility", volatility), ("price", price)):
        if not math.isfinite(v) or v <= 0:
            raise ValueError(f"{name} must be a finite number above zero, not {v!r}")
    if volatility > 1:
        raise ValueError(
            "volatility is a daily share, so 0.02 means 2% a day; "
            f"{volatility!r} looks like a percentage"
        )
