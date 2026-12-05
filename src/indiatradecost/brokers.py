"""Brokerage and depository charges, which differ from broker to broker."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Fee:
    """Brokerage on one executed order.

    With rate left as None the fee is flat. With a rate it is that share of the order's value,
    cut to cap when one is given and raised to minimum.
    """

    flat: float = 0.0
    rate: float | None = None
    cap: float | None = None
    minimum: float = 0.0

    def __call__(self, value: float) -> float:
        if self.rate is None:
            return self.flat
        fee = self.rate * value
        if self.cap is not None:
            fee = min(fee, self.cap)
        return max(fee, self.minimum)


@dataclass(frozen=True)
class Broker:
    """One broker's fees.

    expiry is the brokerage on an option that expires, is exercised or is assigned. dp_charge is
    the depository charge in rupees on a delivery sale of one stock, before GST. Whether a
    second sale of the same stock on the same day is charged again is the broker's to say.
    """

    name: str
    delivery: Fee = Fee()
    intraday: Fee = Fee()
    futures: Fee = Fee()
    options: Fee = Fee()
    expiry: Fee = Fee()
    dp_charge: float = 0.0
    note: str = ""


ANGEL_ONE = Broker(
    name="Angel One",
    delivery=Fee(rate=0.001, cap=20.0, minimum=5.0),
    intraday=Fee(rate=0.001, cap=20.0, minimum=5.0),
    futures=Fee(flat=20.0),
    options=Fee(flat=20.0),
    expiry=Fee(flat=20.0),
    dp_charge=20.0,
    note=(
        "Published rates for individual accounts, read on angelone.in: cash on 22 and 27 Oct "
        "2026, futures on 31 Oct 2026, options on 1 Nov 2026, all checked again on 6 Dec 2026. "
        "Its page gives the depository charge as Rs 20 per scrip per transaction, on the sell side "
        "of a delivery trade only, and its fee table bills it per ISIN debit. It says its brokerage "
        "never exceeds the maximum the exchanges and SEBI permit; this preset does not apply that "
        "cap, which matters only on very small orders."
    ),
)

NO_BROKERAGE = Broker(name="statutory charges only")

BROKERS = {"angelone": ANGEL_ONE, "none": NO_BROKERAGE}
