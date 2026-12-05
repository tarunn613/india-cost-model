"""Fit the square root impact rule's coefficient on your own recording.

    python fit_impact.py books.csv liquidity.csv --out impact_fit.json

See README.md in this folder for what the two files must hold, and for what the fit does and
does not measure.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from fit_spread import read, two_sided

MINUTES = (1, 5, 15, 30, 60, 120, 360)
SESSION = ("09:15:00", "15:15:00")
BINS = 12


def trades(book: pd.DataFrame) -> pd.DataFrame:
    """Signed trades from the day volume rising between snapshots of one stock's book."""
    b = book.sort_values("time").reset_index(drop=True)
    shares = b["volume"].diff()
    price = b["last_price"]
    before_bid, before_ask = b["bid1"].shift(1), b["ask1"].shift(1)
    mid_before = (before_bid + before_ask) / 2
    sign = pd.Series(np.nan, index=b.index)
    sign = sign.mask(price >= before_ask, 1.0)
    sign = sign.mask(price <= before_bid, -1.0)
    sign = sign.mask(sign.isna() & (price > mid_before), 1.0)
    sign = sign.mask(sign.isna() & (price < mid_before), -1.0)
    moved = price.diff()
    sign = sign.mask(sign.isna() & (moved > 0), 1.0)
    sign = sign.mask(sign.isna() & (moved < 0), -1.0)
    sign = sign.ffill().fillna(1.0)
    out = pd.DataFrame(
        {
            "time": b["time"],
            "rupees": shares * price,
            "sign": sign,
        }
    )
    return out[(out["rupees"] > 0) & out["rupees"].notna()]


def mids(book: pd.DataFrame) -> pd.Series:
    """The middle of the book over time, from the two sided snapshots of one stock."""
    b = book[two_sided(book)].sort_values("time")
    return pd.Series(((b["bid1"] + b["ask1"]) / 2).to_numpy(), index=b["time"].to_numpy())


def windows_for(book: pd.DataFrame, minutes: int) -> pd.DataFrame:
    """Net buying and the move of the middle, over clock windows of one stock day."""
    day = book["time"].dt.normalize().iloc[0]
    start = day + pd.Timedelta(SESSION[0])
    end = day + pd.Timedelta(SESSION[1])
    inside = book[(book["time"] >= start) & (book["time"] <= end)]
    if len(inside) < 3:
        return pd.DataFrame()
    t = trades(inside)
    m = mids(inside)
    if m.empty:
        return pd.DataFrame()
    edges = pd.date_range(start, end, freq=f"{minutes}min")
    if len(edges) < 2:
        return pd.DataFrame()
    net = (
        (t["rupees"] * t["sign"])
        .groupby(pd.cut(t["time"], edges, right=False, labels=edges[:-1]), observed=False)
        .sum()
    )
    at = m.reindex(m.index.union(edges)).ffill().reindex(edges)
    rows = []
    for i, left in enumerate(edges[:-1]):
        a, b = at.iloc[i], at.iloc[i + 1]
        q = float(net.get(left, 0.0))
        if not (np.isfinite(a) and np.isfinite(b)) or a <= 0 or b <= 0 or q == 0:
            continue
        rows.append({"q": q, "move": float(np.log(b / a))})
    return pd.DataFrame(rows)


def through_origin(y: np.ndarray, s: np.ndarray, cluster: np.ndarray) -> tuple[float, float]:
    """Y from least squares through zero, with a standard error clustered on stock days."""
    denom = float(s @ s)
    coefficient = float(y @ s) / denom
    resid = y - coefficient * s
    meat = 0.0
    for c in np.unique(cluster):
        pick = cluster == c
        meat += float(s[pick] @ resid[pick]) ** 2
    return coefficient, float(np.sqrt(meat) / denom)


def shape(y: np.ndarray, x: np.ndarray) -> dict:
    """How the move grows with the traded share of a day, in bins, and the log log slope."""
    order = np.argsort(x)
    y, x = y[order], x[order]
    edges = np.unique(np.quantile(x, np.linspace(0, 1, BINS + 1)))
    if len(edges) < 4:
        return {"bins": [], "log_log_slope": None}
    which = np.clip(np.digitize(x, edges[1:-1]), 0, len(edges) - 2)
    bins, xs, ys = [], [], []
    for b in range(len(edges) - 1):
        pick = which == b
        if pick.sum() < 5:
            continue
        mx, my = float(x[pick].mean()), float(y[pick].mean())
        bins.append({"share_of_a_day": round(mx, 8), "n": int(pick.sum()), "move": round(my, 6)})
        if my > 0:
            xs.append(np.log(mx))
            ys.append(np.log(my))
    slope = None
    if len(xs) >= 3:
        slope = round(float(np.polyfit(xs, ys, 1)[0]), 3)
    return {"bins": bins, "log_log_slope": slope}


def fit_minutes(books: pd.DataFrame, liquidity: pd.DataFrame, minutes: int) -> dict:
    rows = []
    for (symbol, _), book in books.groupby(["symbol", books["time"].dt.date], sort=False):
        w = windows_for(book, minutes)
        if w.empty:
            continue
        w["symbol"], w["cluster"] = symbol, f"{symbol} {book['time'].iloc[0].date()}"
        rows.append(w)
    if not rows:
        raise SystemExit(f"no usable windows at {minutes} minutes")
    w = pd.concat(rows, ignore_index=True).merge(liquidity, on="symbol", how="inner")
    w = w[(w["median_day"] > 0) & (w["volatility"] > 0)]
    share = w["q"].abs() / w["median_day"]
    s = np.sign(w["q"]).to_numpy() * np.sqrt(share.to_numpy())
    y = (w["move"] / w["volatility"]).to_numpy()
    keep = np.isfinite(s) & np.isfinite(y) & (s != 0)
    s, y = s[keep], y[keep]
    coefficient, se = through_origin(y, s, w.loc[keep, "cluster"].to_numpy())
    signed = np.sign(w.loc[keep, "q"].to_numpy()) * y
    sh = shape(signed, share.to_numpy()[keep])
    return {
        "Y": round(coefficient, 4),
        "se": round(se, 4),
        "windows": int(keep.sum()),
        "stock_days": int(w.loc[keep, "cluster"].nunique()),
        "log_log_slope": sh["log_log_slope"],
        "median_share_of_a_day": round(float(np.median(share.to_numpy()[keep])), 8),
        "shape": sh["bins"],
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("books", type=Path)
    p.add_argument("liquidity", type=Path)
    p.add_argument("--out", type=Path, default=Path("impact_fit.json"))
    p.add_argument(
        "--minutes",
        type=int,
        nargs="+",
        default=list(MINUTES),
        help=f"window lengths to fit (default: {' '.join(str(m) for m in MINUTES)})",
    )
    args = p.parse_args(argv)

    books = read(args.books)
    books["time"] = pd.to_datetime(books["time"])
    liquidity = read(args.liquidity)
    days = sorted({str(d) for d in books["time"].dt.date})
    print(f"{len(books):,} snapshots, {books['symbol'].nunique():,} stocks, {len(days)} days")

    fits = {}
    for minutes in args.minutes:
        f = fit_minutes(books, liquidity, minutes)
        fits[str(minutes)] = f
        print(
            f"  {minutes:>4} min: Y {f['Y']:.4f} (se {f['se']:.4f}) on {f['windows']:,} windows, "
            f"log log slope {f['log_log_slope']}",
            flush=True,
        )

    out = {"days": days, "windows_minutes": args.minutes, "fits": fits}
    args.out.write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
