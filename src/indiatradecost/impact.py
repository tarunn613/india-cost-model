"""How far your own order moves the price.

The square root rule: the move grows with the square root of what you trade, measured against the
stock's own volatility and its normal day.

    move = Y x daily volatility x square root of (rupees traded / median day rupees)

Y is the one number to fit. We fitted it on our recorded ticks of the 100 largest stocks by
market value, over 17 sessions from 11 Nov to 4 Dec 2026: each trade signed by the side of the
book it hit, net buying added up over clock windows, and the move of the middle price over the
window regressed on the signed square root of net buying, by least squares through zero, with the
stock days as clusters.

    minutes   Y      standard error
    1         0.623  0.006
    5         0.709  0.010
    15        0.782  0.017
    30        0.842  0.022
    60        0.888  0.032
    120       0.882  0.046
    360       0.740  0.079

Y rises with the window up to about an hour, because a longer window holds more of the move,
holds near 0.88 at two hours, and falls at a full day, where only 1,700 windows remain and the
standard error is widest. Fitted on each session alone, Y at 30 minutes ranged from 0.66 to 1.05.
Thirty minutes is the default, being the length an order of ours is actually worked over. The
shape came out with a log log slope between 0.55 and 0.87, depending on the window, against 0.5
for an exact square root, so the rule is an approximation that may understate the move for the
largest orders.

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
