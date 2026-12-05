"""Write a small made up recording, so the fits can be run before you have recorded anything.

    python example_books.py --out-dir /tmp/example

Every number here is invented. It exists to exercise the code, not to tell you anything about any
market. The made up book is built from two planted rules, so the fits have something to find.

The spread widens as a stock thins, by the exponents below, and `fit_spread.py` recovers them to
three decimal places. That is a real check of the spread fit.

The price moves with each minute's net buying. This plants a rule a minute, which adds up over a
longer window to something close to a straight line rather than a square root, because the sign
persists. So `fit_impact.py` on this file returns a Y that grows with the window and a log log
slope near 1, not the 0.5 of a square root. That is the fit telling you the truth about made up
flow, and it is worth seeing: the slope is how you tell a real book from an invented one.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

STOCKS = 40
DAYS = 3
MINUTES = 361
SPREAD_BPS_AT_A_BILLION = 25.0
SPREAD_THINNESS = -0.3
SPREAD_VOLATILITY = 0.4
FLOW_IMPACT_A_MINUTE = 0.8
SIGN_FLIPS = 0.25
NOISE = 0.3


def build(seed: int = 1) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    symbols = [f"STOCK{i:03d}" for i in range(STOCKS)]
    median_day = 10 ** rng.uniform(7.5, 9.8, STOCKS)
    volatility = rng.uniform(0.010, 0.035, STOCKS)
    price0 = 10 ** rng.uniform(1.5, 3.5, STOCKS)
    liquidity = pd.DataFrame(
        {
            "symbol": symbols,
            "median_day": median_day.round(0),
            "volatility": volatility.round(5),
            "group": np.where(median_day > np.median(median_day), "larger", "smaller"),
        }
    )

    rows = []
    for d in range(DAYS):
        day = pd.Timestamp("2026-11-09") + pd.Timedelta(days=d)
        opening = day + pd.Timedelta("09:15:00")
        for i, symbol in enumerate(symbols):
            # planted rule one: a wider book for a thinner stock
            spread_bps = (
                SPREAD_BPS_AT_A_BILLION
                * (median_day[i] / 1e9) ** SPREAD_THINNESS
                * (volatility[i] / 0.02) ** SPREAD_VOLATILITY
            )
            price = price0[i]
            volume = 0.0
            rupees_a_minute = median_day[i] / MINUTES
            sign = 1.0 if rng.random() < 0.5 else -1.0
            for m in range(MINUTES):
                if rng.random() < SIGN_FLIPS:
                    sign = -sign
                rupees = rupees_a_minute * rng.uniform(0.3, 2.0)
                # planted rule two: the square root rule at PLANTED_Y, plus noise
                move = FLOW_IMPACT_A_MINUTE * volatility[i] * sign * np.sqrt(rupees / median_day[i])
                move += rng.normal(0, NOISE * volatility[i] / np.sqrt(MINUTES))
                price = max(price * float(np.exp(move)), 1.0)
                half = price * spread_bps / 2e4
                shares = rupees / price
                volume += shares
                qty = max(shares * rng.uniform(0.5, 2.0), 1.0)
                row = {
                    "time": (opening + pd.Timedelta(minutes=m)).isoformat(),
                    "symbol": symbol,
                    "last_price": round(price, 2),
                    "volume": round(volume, 0),
                }
                for k in range(1, 6):
                    row[f"bid{k}"] = round(price - half * k, 2)
                    row[f"ask{k}"] = round(price + half * k, 2)
                    row[f"bid{k}_qty"] = round(qty * k, 0)
                    row[f"ask{k}_qty"] = round(qty * k, 0)
                rows.append(row)
    return pd.DataFrame(rows), liquidity


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out-dir", type=Path, default=Path("example"))
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args(argv)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    books, liquidity = build(args.seed)
    books.to_csv(args.out_dir / "books.csv", index=False)
    liquidity.to_csv(args.out_dir / "liquidity.csv", index=False)
    print(f"{len(books):,} snapshots of {liquidity['symbol'].nunique()} made up stocks")
    print(
        f"planted: spread thinness {SPREAD_THINNESS}, spread volatility {SPREAD_VOLATILITY}, "
        f"flow impact {FLOW_IMPACT_A_MINUTE} a minute"
    )
    print(f"wrote {args.out_dir / 'books.csv'} and {args.out_dir / 'liquidity.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
