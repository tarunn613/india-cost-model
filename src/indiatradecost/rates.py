"""Statutory rates on Indian equity trades, each with the date it was read and its source.

Rates change, often at a Union Budget or an exchange circular. Every rate here says when it was
read and where from. Check them before relying on them, and pass your own Rates for another period.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

CRORE = 1e7


@dataclass(frozen=True)
class Rates:
    """One set of statutory rates.

    Each rate is a share of the traded value, charged on each side unless its name says buy or
    sell. For options the traded value is the premium, except stt_exercise, which is a share of an
    exercised option's intrinsic value and is paid by its holder. exchange maps a venue to a
    segment ("cash", "futures" or "options") to that exchange's transaction charge.
    """

    in_force_from: str
    read_on: str
    stt_delivery: float
    stt_intraday_sell: float
    stt_futures_sell: float
    stt_options_sell: float
    stt_exercise: float
    stamp_delivery_buy: float
    stamp_intraday_buy: float
    stamp_futures_buy: float
    stamp_options_buy: float
    exchange: Mapping[str, Mapping[str, float]]
    ipft: float
    sebi: float
    gst: float
    sources: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))


RATES = Rates(
    in_force_from="2026-04-01",
    read_on="2026-10-22 to 2026-11-01, checked again 2026-12-06",
    stt_delivery=0.001,
    stt_intraday_sell=0.00025,
    stt_futures_sell=0.0005,
    stt_options_sell=0.0015,
    stt_exercise=0.0015,
    stamp_delivery_buy=0.00015,
    stamp_intraday_buy=0.00003,
    stamp_futures_buy=0.00002,
    stamp_options_buy=0.00003,
    exchange=MappingProxyType(
        {
            "NSE": MappingProxyType(
                {"cash": 306.99 / CRORE, "futures": 182.99 / CRORE, "options": 0.000355299}
            ),
            "BSE": MappingProxyType({"options": 0.000325}),
        }
    ),
    ipft=0.01 / CRORE,
    sebi=10 / CRORE,
    gst=0.18,
    sources=MappingProxyType(
        {
            "stt": (
                "Cash: Angel One's charges page, read 22 and 27 Oct 2026. Futures and options: "
                "Angel One's pricing and charges pages, read 31 Oct and 1 Nov 2026. The higher "
                "futures and options rates from 1 Apr 2026 follow the Union Budget of "
                "1 Feb 2026, as reported in the press."
            ),
            "stamp": (
                "Angel One's charges pages, read 22 Oct to 1 Nov 2026. The uniform stamp duty "
                "on securities began on 1 Jul 2020."
            ),
            "exchange": (
                "NSE cash: NSE circular NSE/FA/73061 of 27 Feb 2026, in force from 1 Mar 2026. "
                "NSE futures: Angel One's pricing page, read 31 Oct 2026, agreeing with "
                "Zerodha's charges page. Options on NSE and BSE: Angel One's exchange "
                "transaction charges page, read 1 Nov 2026. BSE's 0.0325% is its rate on Sensex "
                "and Bankex options; it charges 0.005% on Sensex 50 and stock options, which "
                "this package does not separate. All rates checked again against Angel One's and "
                "Zerodha's charges pages on 6 Dec 2026."
            ),
            "ipft": (
                "NSE's investor protection fund levy, Rs 0.01 a crore on each side of an NSE "
                "order: NSE circular NSE/FA/73061 and Angel One's charges pages. BSE's own charge "
                "is not modelled."
            ),
            "sebi": "SEBI's turnover fee, Rs 10 a crore on each side: Angel One's charges page.",
            "gst": (
                "18% on brokerage, exchange charges, the IPFT levy, the SEBI fee and depository "
                "charges: Angel One's charges page."
            ),
        }
    ),
)
