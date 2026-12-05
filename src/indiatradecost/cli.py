"""The command line: indiatradecost order|round-trip|expiry|trade|calibration ..."""

from __future__ import annotations

import argparse
import sys
from datetime import date

from .brokers import BROKERS
from .calibration import (
    by_group,
    calibration_file,
    default_minutes,
    fitted_minutes,
    impact_fit,
    measured_on,
    own_file,
)
from .charges import SEGMENTS, SIDES, Charges, expiry, order, round_trip
from .model import Stock, leg_cost, round_trip_cost
from .rates import RATES

LINES = (
    ("brokerage", "Brokerage"),
    ("stt", "STT"),
    ("exchange", "Exchange charge"),
    ("ipft", "IPFT levy"),
    ("sebi", "SEBI fee"),
    ("stamp", "Stamp duty"),
    ("dp", "Depository charge"),
    ("gst", "GST"),
)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "calibration":
            print(_calibration_report())
        elif args.command == "trade":
            print(_trade_report(args, BROKERS[args.broker]))
        else:
            print(_charges_report(args, BROKERS[args.broker]))
    except (ValueError, OSError) as err:
        print(f"indiatradecost: {err}", file=sys.stderr)
        return 2
    return 0


def _charges_report(args, broker) -> str:
    if args.command == "order":
        value = args.value
        charges = order(
            args.segment, args.side, value, broker, venue=args.venue, dp_debits=args.dp_debits
        )
        title = f"{args.segment} {args.side} of Rs {value:,.2f} on {args.venue}"
    elif args.command == "round-trip":
        value = args.buy_value
        charges = round_trip(
            args.segment,
            args.buy_value,
            args.sell_value,
            broker,
            venue=args.venue,
            dp_debits=args.dp_debits,
        )
        title = (
            f"{args.segment} round trip, bought for Rs {args.buy_value:,.2f} and sold for "
            f"Rs {args.sell_value:,.2f}, on {args.venue}"
        )
    else:
        value = args.intrinsic_value
        charges = expiry(value, broker, long=not args.short)
        side = "short" if args.short else "long"
        title = f"{side} option at expiry, intrinsic value Rs {value:,.2f}"
    return _report(title, charges, value, broker.name)


def _report(title: str, charges: Charges, value: float, broker: str) -> str:
    rows = [title[:1].upper() + title[1:], f"Brokerage: {broker}", ""]
    rows += [f"  {label:<18}{getattr(charges, key):>14,.2f}" for key, label in LINES]
    total = f"  {'Total':<18}{charges.total:>14,.2f}"
    if value > 0:
        total += f"   {charges.bps(value):.2f} bps of Rs {value:,.2f}"
    rows += [total, ""]
    rows.append(
        f"Rates in force from {RATES.in_force_from}, read {RATES.read_on}. "
        "Check them before relying on them."
    )
    return "\n".join(rows)


def _trade_report(args, broker) -> str:
    if not args.value > 0:
        raise ValueError("value must be a number of rupees above zero")
    stock = Stock(median_day=args.median_day, volatility=args.volatility, price=args.price)
    minutes = default_minutes() if args.minutes is None else args.minutes
    shared = {
        "when": args.date,
        "broker": broker,
        "segment": args.segment,
        "window": args.window,
        "minutes": minutes,
    }
    if args.side:
        cost = leg_cost(stock, args.value, args.side, **shared)
        what = f"{args.segment} {args.side} of Rs {args.value:,.2f}"
    else:
        cost = round_trip_cost(stock, args.value, **shared)
        what = f"{args.segment} round trip of Rs {args.value:,.2f} a side"
    rows = [
        f"{what[:1].upper() + what[1:]} on {args.date}",
        f"Brokerage: {broker.name}",
        (
            f"Stock: median day Rs {stock.median_day / 1e7:,.1f} crore, "
            f"daily volatility {stock.volatility:.2%}, price Rs {stock.price:,.2f}"
        ),
        "",
    ]
    for key, label in (
        ("charges", "Charges"),
        ("spread", "Spread"),
        ("impact", "Impact"),
    ):
        amount = cost.charges.total if key == "charges" else getattr(cost, key)
        rows.append(f"  {label:<18}{amount:>14,.2f}{amount / args.value * 1e4:>10.2f} bps")
    rows += [
        f"  {'Total':<18}{cost.total:>14,.2f}{cost.bps():>10.2f} bps",
        "",
        (
            f"Charges from today's published rates, in force from {RATES.in_force_from}, with "
            f"the delivery tax in force on {args.date}."
        ),
        (
            f"Spread and impact from {_whose()} on {_sessions()}, "
            f"at a {minutes} minute window."
        ),
    ]
    return "\n".join(rows)


def _calibration_report() -> str:
    m = measured_on()
    rows = [
        "What the spread and impact models were fitted on",
        "",
        f"  File            {own_file() or 'the one that ships with the package'}",
        f"  Sessions        {_sessions()}",
        *(
            f"  {label:<16}{m[key]}"
            for label, key in (
                ("Venue", "venue"),
                ("Book", "book"),
                ("Universe", "universe"),
                ("Groups", "groups"),
            )
            if m.get(key)
        ),
        f"  Spread fit      {m.get('stocks_in_the_spread_fit', 'not stated')} stocks",
        f"  Impact fit      {m.get('impact_fitted_on') or _stock_days(m)}",
    ]
    groups = by_group("open")
    if groups:
        rows += [
            "",
            "The spread measured and fitted, by size group, in the opening window",
            "",
            f"  {'Group':<14}{'Stocks':>7}{'Measured':>11}{'Fitted':>9}{'Median day':>15}",
        ]
        for r in groups:
            rows.append(
                f"  {r['group']:<14}{r['stocks']:>7}{r['spread_bps_measured']:>9.2f} bps"
                f"{r['spread_bps_fitted']:>7.2f} bps{r['median_day_crore']:>9,.0f} crore"
            )
    rows += ["", "The impact coefficient Y, by window length", ""]
    rows.append(f"  {'Minutes':<10}{'Y':>8}{'Std error':>12}{'Windows':>10}")
    for minutes in fitted_minutes():
        f = impact_fit(minutes)
        n = f"{f['windows']:,}" if isinstance(f.get("windows"), int) else ""
        rows.append(f"  {minutes:<10}{f['Y']:>8.3f}{f['se']:>12.3f}{n:>10}")
    rows += ["", f"The default window is {default_minutes()} minutes."]
    if not own_file():
        rows.append("The recorded books and ticks behind these fits are not published.")
    if calibration_file().get("credit"):
        rows += [
            "",
            "These fitted numbers are licensed under CC BY 4.0. Credit them when you reuse them:",
            calibration_file()["credit"],
        ]
    return "\n".join(rows)


def _stock_days(m: dict) -> str:
    return f"{m.get('stock_days_in_the_impact_fit', 'not stated')} stock days"


def _whose() -> str:
    path = own_file()
    return f"your calibration file, {path}," if path else "our own fit"


def _sessions() -> str:
    days = measured_on().get("days") or []
    if not days:
        return "sessions the file does not list"
    return f"{len(days)} recorded sessions, {days[0]} to {days[-1]}"


def _rupees(text: str) -> float:
    """Rupees from a plain number, or one with a crore or lakh suffix: 268.7cr, 50L, 2687000000."""
    s = text.strip().lower().replace(",", "").replace("_", "")
    for suffix, scale in (("cr", 1e7), ("crore", 1e7), ("l", 1e5), ("lakh", 1e5)):
        if s.endswith(suffix):
            return float(s[: -len(suffix)]) * scale
    return float(s)


def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--broker",
        choices=sorted(BROKERS),
        default="angelone",
        help="whose brokerage applies; 'none' gives statutory charges only (default: angelone)",
    )
    trade = argparse.ArgumentParser(add_help=False)
    trade.add_argument("segment", choices=SEGMENTS)
    trade.add_argument("--venue", choices=("NSE", "BSE"), default="NSE")
    trade.add_argument(
        "--dp-debits",
        type=int,
        default=1,
        help="depository debits on a delivery sale (default: 1)",
    )
    parser = argparse.ArgumentParser(
        prog="indiatradecost",
        description="Brokerage, taxes and fees on an Indian equity, futures or options trade.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser(
        "order",
        parents=[common, trade],
        help="one executed order",
        description="Charges on one executed order.",
    )
    one.add_argument("side", choices=SIDES)
    one.add_argument(
        "value", type=_rupees, help="rupees: price times quantity, or premium times units"
    )
    both = sub.add_parser(
        "round-trip",
        parents=[common, trade],
        help="a buy and a sell",
        description="Charges on a buy and a sell.",
    )
    both.add_argument("buy_value", type=_rupees, help="rupees paid on the buy")
    both.add_argument("sell_value", type=_rupees, help="rupees received on the sell")
    end = sub.add_parser(
        "expiry",
        parents=[common],
        help="an index option left to expire",
        description="Charges on an index option left to expire, exercised or assigned.",
    )
    end.add_argument("intrinsic_value", type=_rupees, help="rupees in the money times units, or 0")
    end.add_argument("--short", action="store_true", help="the writer's side: no STT")
    whole = sub.add_parser(
        "trade",
        parents=[common],
        help="the whole cost: charges, the spread and your impact",
        description=(
            "What a cash equity trade really costs: published charges at the order's own size, "
            "half the fitted spread, and the fitted impact of that size."
        ),
    )
    whole.add_argument("value", type=_rupees, help="rupees a side: price times quantity")
    whole.add_argument(
        "--median-day",
        type=_rupees,
        required=True,
        help="the stock's median daily rupees traded on NSE over six months, e.g. 268.7cr",
    )
    whole.add_argument(
        "--volatility",
        type=float,
        required=True,
        help="its daily return standard deviation over sixty sessions, as a share, e.g. 0.018",
    )
    whole.add_argument("--price", type=_rupees, required=True, help="its price in rupees")
    whole.add_argument(
        "--date",
        default=date.today().isoformat(),
        help="the trade date, which sets the tax and the tick (default: today)",
    )
    whole.add_argument("--segment", choices=("delivery", "intraday"), default="delivery")
    whole.add_argument(
        "--side", choices=SIDES, default=None, help="one leg only (default: a round trip)"
    )
    whole.add_argument(
        "--window",
        choices=("open", "day"),
        default="open",
        help="which window's spread fit to use (default: open)",
    )
    whole.add_argument(
        "--minutes",
        type=int,
        default=None,
        help="the impact window in minutes (default: the calibration's own, 30 for ours)",
    )
    sub.add_parser(
        "calibration",
        help="what the spread and impact models were fitted on",
        description="What the spread and impact models were fitted on, and the fits themselves.",
    )
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
