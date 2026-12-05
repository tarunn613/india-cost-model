"""What a trade really costs on the Indian market: charges, the spread, and your own impact.

Two layers, kept apart on purpose.

Published rates, which anyone can look up: brokerage, the securities transaction tax, exchange
charges, the investor protection levy, the SEBI fee, stamp duty, GST and depository charges, each
with the circular or page it was read from.

Our own research, measured on our own recording of the NSE order book: how wide the book is for a
stock of a given size, and how far an order of a given size moves the price. The recorded books
are not published. The fitted coefficients, their standard errors and the medians by size group
are.

>>> from india_cost_model import ANGEL_ONE, Stock, round_trip, round_trip_cost
>>> round(round_trip("delivery", 150_000, 150_000, ANGEL_ONE).bps(150_000), 2)
26.97
>>> s = Stock(median_day=268.7e7, volatility=0.018, price=1_500.0)
>>> round(round_trip_cost(s, 150_000, when="2026-11-20").bps(), 2)
32.92
"""

from .brokers import ANGEL_ONE, BROKERS, NO_BROKERAGE, Broker, Fee
from .calibration import (
    by_group,
    calibration_file,
    depth_fit,
    fitted_minutes,
    impact_fit,
    measured_on,
    spread_fit,
)
from .charges import SEGMENTS, SIDES, Charges, expiry, order, round_trip
from .history import stt_delivery, tick
from .impact import coefficient, impact_share, standard_error
from .model import Cost, Stock, leg_cost, round_trip_cost
from .rates import CRORE, RATES, Rates
from .spread import depth_rupees, half_spread_share, spread_bps, spread_share

__version__ = "0.1.0"

__all__ = [
    "ANGEL_ONE",
    "BROKERS",
    "CRORE",
    "NO_BROKERAGE",
    "RATES",
    "SEGMENTS",
    "SIDES",
    "Broker",
    "Charges",
    "Cost",
    "Fee",
    "Rates",
    "Stock",
    "by_group",
    "calibration_file",
    "coefficient",
    "depth_fit",
    "depth_rupees",
    "expiry",
    "fitted_minutes",
    "half_spread_share",
    "impact_fit",
    "impact_share",
    "leg_cost",
    "measured_on",
    "order",
    "round_trip",
    "round_trip_cost",
    "spread_bps",
    "spread_fit",
    "spread_share",
    "standard_error",
    "stt_delivery",
    "tick",
]
