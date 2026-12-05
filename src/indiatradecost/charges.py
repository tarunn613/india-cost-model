"""What one order costs, line by line: brokerage, taxes, exchange and regulator fees, and GST."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, fields

from .brokers import Broker
from .rates import RATES, Rates

SEGMENTS = ("delivery", "intraday", "futures", "options")
SIDES = ("buy", "sell")
_EXCHANGE_SEGMENT = {
    "delivery": "cash",
    "intraday": "cash",
    "futures": "futures",
    "options": "options",
}


@dataclass(frozen=True)
class Charges:
    """Rupees charged, line by line.

    gst is the tax on brokerage, the exchange charge, the IPFT levy, the SEBI fee and the
    depository charge. STT and stamp duty carry no GST.
    """

    brokerage: float = 0.0
    stt: float = 0.0
    exchange: float = 0.0
    ipft: float = 0.0
    sebi: float = 0.0
    stamp: float = 0.0
    dp: float = 0.0
    gst: float = 0.0

    @property
    def total(self) -> float:
        return sum(getattr(self, f.name) for f in fields(self))

    def bps(self, value: float) -> float:
        """The total in basis points of value: 0 for nothing charged on nothing."""
        return _bps(self.total, value)

    def as_dict(self) -> dict[str, float]:
        out = asdict(self)
        out["total"] = self.total
        return out

    def __add__(self, other: object) -> Charges:
        if not isinstance(other, Charges):
            return NotImplemented
        return Charges(
            **{f.name: getattr(self, f.name) + getattr(other, f.name) for f in fields(self)}
        )

    def __radd__(self, other: object) -> Charges:
        if other == 0:
            return self
        return self.__add__(other)


def order(
    segment: str,
    side: str,
    value: float,
    broker: Broker,
    *,
    venue: str = "NSE",
    rates: Rates = RATES,
    dp_debits: int = 1,
) -> Charges:
    """Charges on one executed order worth value rupees.

    segment is "delivery", "intraday", "futures" or "options", and side is "buy" or "sell".
    value is the price times the quantity; for options it is the premium times the units (lots
    times the lot size). venue is "NSE", or "BSE" for index options; NSE's investor protection
    levy is charged on NSE orders only. dp_debits sets how many depository charges a delivery sale
    carries, one by default: Angel One's page says "per scrip per transaction" without saying
    whether two sales of one stock on a day count once or twice. An order worth nothing is no
    order, and costs nothing.
    """
    _check(segment, side, value, venue, rates)
    if dp_debits < 0:
        raise ValueError("dp_debits cannot be negative")
    if value == 0:
        return Charges()
    buy = side == "buy"
    brokerage = getattr(broker, segment)(value)
    exchange = rates.exchange[venue][_EXCHANGE_SEGMENT[segment]] * value
    ipft = rates.ipft * value if venue == "NSE" else 0.0
    sebi = rates.sebi * value
    stt = _stt(segment, buy, rates) * value
    stamp = _stamp(segment, rates) * value if buy else 0.0
    dp = broker.dp_charge * dp_debits if segment == "delivery" and not buy else 0.0
    gst = rates.gst * (brokerage + exchange + ipft + sebi + dp)
    return Charges(brokerage, stt, exchange, ipft, sebi, stamp, dp, gst)


def round_trip(
    segment: str,
    buy_value: float,
    sell_value: float,
    broker: Broker,
    *,
    venue: str = "NSE",
    rates: Rates = RATES,
    dp_debits: int = 1,
) -> Charges:
    """Charges on a buy worth buy_value and a sell worth sell_value, in either order."""
    common = {"venue": venue, "rates": rates}
    return order(segment, "buy", buy_value, broker, **common) + order(
        segment, "sell", sell_value, broker, dp_debits=dp_debits, **common
    )


def expiry(intrinsic_value: float, broker: Broker, *, long: bool, rates: Rates = RATES) -> Charges:
    """Charges on an index option left to expire, exercised or assigned.

    intrinsic_value is in rupees: how far the option finished in the money times its units, or
    0 when it expired worthless. The holder of an option that finishes in the money pays STT on
    its intrinsic value; the writer does not. The broker's expiry fee applies either way. No
    exchange charge, SEBI fee or stamp duty is added here, so check a contract note before
    relying on it. Stock options and stock futures settle by delivery, which this does not cover.
    """
    if not math.isfinite(intrinsic_value) or intrinsic_value < 0:
        raise ValueError("intrinsic_value must be a finite number of rupees, zero or more")
    brokerage = broker.expiry(intrinsic_value)
    stt = rates.stt_exercise * intrinsic_value if long else 0.0
    return Charges(brokerage=brokerage, stt=stt, gst=rates.gst * brokerage)


def _check(segment: str, side: str, value: float, venue: str, rates: Rates) -> None:
    if segment not in SEGMENTS:
        raise ValueError(f"segment must be one of {', '.join(SEGMENTS)}, not {segment!r}")
    if side not in SIDES:
        raise ValueError(f"side must be buy or sell, not {side!r}")
    if not math.isfinite(value) or value < 0:
        raise ValueError("value must be a finite number of rupees, zero or more")
    if _EXCHANGE_SEGMENT[segment] not in rates.exchange.get(venue, {}):
        raise ValueError(f"no {venue} rate for {segment}; BSE is covered for index options only")


def _bps(total: float, value: float) -> float:
    if value == 0:
        if total == 0:
            return 0.0
        raise ValueError("basis points of a value of nothing are not defined")
    return total / value * 1e4


def _stt(segment: str, buy: bool, rates: Rates) -> float:
    if segment == "delivery":
        return rates.stt_delivery
    if buy:
        return 0.0
    return {
        "intraday": rates.stt_intraday_sell,
        "futures": rates.stt_futures_sell,
        "options": rates.stt_options_sell,
    }[segment]


def _stamp(segment: str, rates: Rates) -> float:
    return {
        "delivery": rates.stamp_delivery_buy,
        "intraday": rates.stamp_intraday_buy,
        "futures": rates.stamp_futures_buy,
        "options": rates.stamp_options_buy,
    }[segment]
