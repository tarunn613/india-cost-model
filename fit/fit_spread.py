"""Fit the spread and depth of the book against each stock's own liquidity.

    python fit_spread.py books.parquet liquidity.csv --out spread_fit.json

This is the code that produced the package's spread and depth fit, with one change: it reads
plain files instead of our recorder's folders. Run on our recording, it reproduces the shipped
numbers exactly. See README.md in this folder for what the two files must hold.

For each stock and day, the median over a window's minutes of the quoted spread, the rupees
resting on five levels of each side, the top of the book and the price; then the median of those
over the days. Across stocks, by least squares:

    log(spread in bps) = a + b log(median day) + c log(volatility) + d log(price)

and the same for log(depth), depth being the mean of the two sides' medians.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

WINDOWS = {"open": ("09:16", "09:30"), "day": ("09:16", "15:15")}
LEVELS = 5
# NSE's tick by price, as in force from 15 Apr 2025, for the share of minutes at one tick.
TICKS = ((250.0, 0.01), (1000.0, 0.05), (5000.0, 0.10), (10000.0, 0.50), (20000.0, 1.0))
TOP_TICK = 5.0


def ist(times: pd.Series) -> pd.Series:
    """Times in IST: a time with a zone is converted, a time without one is taken as IST."""
    t = pd.to_datetime(times)
    return t.dt.tz_convert("Asia/Kolkata") if t.dt.tz is not None else t


def read(path: Path) -> pd.DataFrame:
    """A .csv or .parquet file, or a folder of them read in name order."""
    if path.is_dir():
        files = sorted(p for p in path.iterdir() if p.suffix in (".csv", ".parquet"))
        return pd.concat([read(p) for p in files], ignore_index=True)
    return pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)


def tick_table(price) -> np.ndarray:
    p = np.asarray(price, dtype="float64")
    out = np.full(p.shape, TOP_TICK)
    for bound, size in reversed(TICKS):
        out = np.where(p < bound, size, out)
    return out


def two_sided(b: pd.DataFrame) -> np.ndarray:
    return (b["bid1"].to_numpy() > 0) & (b["ask1"].to_numpy() > b["bid1"].to_numpy())


def levels(b: pd.DataFrame, side: str) -> pd.Series:
    """Rupees resting on the levels the file holds, on one side; a missing level counts as none."""
    total = pd.Series(0.0, index=b.index)
    for k in range(1, LEVELS + 1):
        if f"{side}{k}" in b.columns and f"{side}{k}_qty" in b.columns:
            total = total + b[f"{side}{k}"] * b[f"{side}{k}_qty"]
    return total


def day_stats(b: pd.DataFrame, day: str) -> pd.DataFrame:
    """One day's medians for every stock, in each window."""
    b = b[two_sided(b)].copy()
    hm = b["time"].dt.strftime("%H:%M")
    mid = (b["bid1"] + b["ask1"]) / 2
    b["spread_bps"] = (b["ask1"] - b["bid1"]) / mid * 1e4
    b["mid"] = mid
    b["depth_bid"] = levels(b, "bid")
    b["depth_ask"] = levels(b, "ask")
    b["top_bid"] = b["bid1"] * b["bid1_qty"] if "bid1_qty" in b else np.nan
    b["top_ask"] = b["ask1"] * b["ask1_qty"] if "ask1_qty" in b else np.nan
    b["one_tick"] = (b["ask1"] - b["bid1"]) <= tick_table(mid.to_numpy()) * 1.0001
    out = []
    for w, (lo, hi) in WINDOWS.items():
        x = b[(hm >= lo) & (hm <= hi)]
        g = x.groupby("symbol").agg(
            spread_bps=("spread_bps", "median"),
            depth_bid=("depth_bid", "median"),
            depth_ask=("depth_ask", "median"),
            top_bid=("top_bid", "median"),
            top_ask=("top_ask", "median"),
            one_tick=("one_tick", "mean"),
            mid=("mid", "median"),
            minutes=("spread_bps", "size"),
        )
        g["window"], g["day"] = w, day
        out.append(g.reset_index())
    return pd.concat(out, ignore_index=True)


def fit(y: np.ndarray, x: np.ndarray) -> dict:
    """Least squares with plain standard errors."""
    X = np.column_stack([np.ones(len(y)), x])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    dof = len(y) - X.shape[1]
    s2 = float(resid @ resid) / dof
    se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X)))
    r2 = 1 - float(resid @ resid) / float(((y - y.mean()) ** 2).sum())
    names = ["a", "b_log_median_day", "c_log_volatility", "d_log_price"]
    return {
        "coef": dict(zip(names, beta.round(6).tolist(), strict=True)),
        "se": dict(zip(names, se.round(6).tolist(), strict=True)),
        "r2": round(r2, 4),
        "resid_sd": round(float(np.sqrt(s2)), 4),
        "n": len(y),
    }


def predict(coef: dict, med, vol, price) -> np.ndarray:
    return np.exp(
        coef["a"]
        + coef["b_log_median_day"] * np.log(med)
        + coef["c_log_volatility"] * np.log(vol)
        + coef["d_log_price"] * np.log(price)
    )


def liquidity_table(path: Path) -> pd.DataFrame:
    """The liquidity file, indexed by stock, with the names the fit uses."""
    a = read(path)
    a["symbol"] = a["symbol"].astype(str)
    a = a.set_index("symbol")
    a = a.rename(columns={"median_day": "value_med6", "volatility": "vol60"})
    if "group" not in a.columns:
        a["group"] = "all"
    return a[["value_med6", "vol60", "group"]]


def run(books: pd.DataFrame, liquidity: pd.DataFrame, month: str | None = None) -> dict:
    books = books.copy()
    books["time"] = ist(books["time"])
    books["symbol"] = books["symbol"].astype(str)
    days = sorted({str(d) for d in books["time"].dt.date})
    print(f"Spreads 1 of 3: the books of {len(days)} days", flush=True)
    per_day = []
    for i, (day, b) in enumerate(books.groupby(books["time"].dt.date.astype(str), sort=True), 1):
        per_day.append(day_stats(b, day))
        print(f"  day {i} of {len(days)}, {day}: {b['symbol'].nunique()} stocks", flush=True)
    s = pd.concat(per_day, ignore_index=True)
    stock = (
        s.groupby(["window", "symbol"])
        .agg(
            spread_bps=("spread_bps", "median"),
            depth_bid=("depth_bid", "median"),
            depth_ask=("depth_ask", "median"),
            top_bid=("top_bid", "median"),
            top_ask=("top_ask", "median"),
            one_tick=("one_tick", "mean"),
            mid=("mid", "median"),
            days=("day", "nunique"),
        )
        .reset_index()
    )
    stock["depth"] = (stock["depth_bid"] + stock["depth_ask"]) / 2

    print("Spreads 2 of 3: each stock's median day, volatility and group", flush=True)
    a = liquidity.reindex(sorted(stock["symbol"].unique()))
    stock = stock.merge(a, left_on="symbol", right_index=True, how="left")

    print("Spreads 3 of 3: the fits", flush=True)
    fits, groups = {}, {}
    for w in WINDOWS:
        x = stock[(stock["window"] == w)].dropna(subset=["value_med6", "vol60", "spread_bps"])
        x = x[(x["value_med6"] > 0) & (x["vol60"] > 0) & (x["spread_bps"] > 0) & (x["depth"] > 0)]
        X = np.column_stack([np.log(x["value_med6"]), np.log(x["vol60"]), np.log(x["mid"])])
        fs = fit(np.log(x["spread_bps"].to_numpy()), X)
        fd = fit(np.log(x["depth"].to_numpy()), X)
        x = x.assign(
            spread_fit=predict(fs["coef"], x["value_med6"], x["vol60"], x["mid"]),
            depth_fit=predict(fd["coef"], x["value_med6"], x["vol60"], x["mid"]),
        )
        fits[w] = {"spread": fs, "depth": fd}
        g = x.groupby("group").agg(
            stocks=("symbol", "size"),
            spread_bps=("spread_bps", "median"),
            spread_fit=("spread_fit", "median"),
            depth_crore=("depth", lambda v: float(np.median(v)) / 1e7),
            depth_fit_crore=("depth_fit", lambda v: float(np.median(v)) / 1e7),
            median_day_crore=("value_med6", lambda v: float(np.median(v)) / 1e7),
            one_tick_share=("one_tick", "median"),
        )
        groups[w] = g.round(3).reset_index().to_dict(orient="records")
        print(
            f"  {w} window: spread R2 {fs['r2']}, b {fs['coef']['b_log_median_day']:+.3f}, "
            f"c {fs['coef']['c_log_volatility']:+.3f}, d {fs['coef']['d_log_price']:+.3f}; "
            f"depth R2 {fd['r2']}, {fs['n']} stocks",
            flush=True,
        )
    return {
        "days": days,
        "attributes_month": month,
        "windows": {w: list(v) for w, v in WINDOWS.items()},
        "fits": fits,
        "groups": groups,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("books", type=Path, help="a books file, or a folder of them")
    p.add_argument("liquidity", type=Path)
    p.add_argument("--out", type=Path, default=Path("spread_fit.json"))
    p.add_argument("--month", default=None, help="the month the liquidity figures are from")
    args = p.parse_args(argv)
    result = run(read(args.books), liquidity_table(args.liquidity), args.month)
    args.out.write_text(json.dumps(result, indent=1) + "\n", newline="\n")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
