"""How far your own order moves the price.

The square root rule: the move grows with the square root of what you trade, measured against the
stock's own volatility and its normal day.

    move = Y x daily volatility x square root of (rupees traded / median day rupees)

Y is the one number to fit. We fitted it on our recorded ticks of the 100 largest stocks by
market value, over eight sessions: each trade signed by the side of the book it hit, net buying added up over clock windows, and the move of the middle price over the
window regressed on the signed square root of net buying, by least squares through zero, with the
stock days as clusters.

    minutes   Y      standard error
    1         0.610  0.008
    5         0.689  0.014
    15        0.761  0.021
    30        0.823  0.032
    60        0.872  0.048
    120       0.888  0.073
    360       0.628  0.121

Y rises with the window because a longer window holds more of the move, and falls again at a full
day, where only 800 windows remain and the standard error is large. Thirty minutes is the default,
being the length an order of ours is actually worked over. The shape of the relation came out with
a log log slope near 0.55, against 0.5 for an exact square root.

Two honest limits. First, Y comes from the 100 large caps only. Smaller stocks are priced with
the same Y and their own volatility and median day, which is an extrapolation we have not tested.
Second, this measures the market's own net buying, everybody's orders together, not one
trader's large order worked over time. The square root rule was found on single large orders, and
a slice worked through a window pays on average less than the move measured at the window's end.
Charging the whole fitted move is therefore cautious rather than optimistic.
"""

from __future__ import annotations

import math

from .calibration import impact_fit

DEFAULT_MINUTES = 30


def coefficient(minutes: int = DEFAULT_MINUTES) -> float:
    """Y at one window length."""
    return float(impact_fit(minutes)["Y"])


def standard_error(minutes: int = DEFAULT_MINUTES) -> float:
    """The standard error of Y at one window length."""
    return float(impact_fit(minutes)["se"])


def impact_share(
    value: float,
    median_day: float,
    volatility: float,
    *,
    minutes: int = DEFAULT_MINUTES,
    y: float | None = None,
) -> float:
    """The move an order of value rupees makes, as a share of the price.

    Pass your own `y` to charge a coefficient of your own, fitted on your own fills.
    """
    _check(value, median_day, volatility)
    if value == 0:
        return 0.0
    coef = coefficient(minutes) if y is None else float(y)
    return coef * volatility * math.sqrt(value / median_day)


def _check(value: float, median_day: float, volatility: float) -> None:
    if not math.isfinite(value) or value < 0:
        raise ValueError("value must be a finite number of rupees, zero or more")
    for name, v in (("median_day", median_day), ("volatility", volatility)):
        if not math.isfinite(v) or v <= 0:
            raise ValueError(f"{name} must be a finite number above zero, not {v!r}")
