"""Fit the spread and depth of the book against each stock's own liquidity.

    python fit_spread.py books.csv liquidity.csv --out spread_fit.json

See README.md in this folder for what the two files must hold.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

WINDOWS = {"open": ("09:16", "09:30"), "day": ("09:16", "15:15")}
LEVELS = 5


def read(path: Path) -> pd.DataFrame:
    if path.suffix == ".parquet":
        return pd.read_parquet(path)
    return pd.read_csv(path)


def two_sided(b: pd.DataFrame) -> pd.Series:
    """Rows where both sides of the book stand and the offer is above the bid."""
    return (b["bid1"] > 0) & (b["ask1"] > 0) & (b["ask1"] > b["bid1"])


def levels(b: pd.DataFrame, side: str) -> pd.Series:
    """Rupees resting on the levels present in the file, for one side."""
    total = pd.Series(0.0, index=b.index)
    for k in range(1, LEVELS + 1):
        price, qty = f"{side}{k}", f"{side}{k}_qty"
        if price in b.columns and qty in b.columns:
            total = total + b[price].fillna(0) * b[qty].fillna(0)
    return total


def per_stock(books: pd.DataFrame, window: str) -> pd.DataFrame:
    """Each stock's median spread, depth and price in a window, over all its days."""
    lo, hi = WINDOWS[window]
    b = books[two_sided(books)].copy()
    clock = b["time"].dt.strftime("%H:%M")
    b = b[(clock >= lo) & (clock <= hi)]
    if b.empty:
        raise SystemExit(f"no two sided snapshots in the {window} window, {lo} to {hi}")
    mid = (b["bid1"] + b["ask1"]) / 2
    b["spread_bps"] = (b["ask1"] - b["bid1"]) / mid * 1e4
    b["mid"] = mid
    b["depth"] = (levels(b, "bid") + levels(b, "ask")) / 2
    b["date"] = b["time"].dt.date
    day = b.groupby(["symbol", "date"]).agg(
        spread_bps=("spread_bps", "median"),
        depth=("depth", "median"),
        mid=("mid", "median"),
        snapshots=("spread_bps", "size"),
    )
    out = day.groupby("symbol").agg(
        spread_bps=("spread_bps", "median"),
        depth=("depth", "median"),
        mid=("mid", "median"),
        days=("snapshots", "size"),
        snapshots=("snapshots", "sum"),
    )
    return out.reset_index()


def least_squares(y: np.ndarray, x: np.ndarray) -> dict:
    """log y on a constant and the columns of x, with plain standard errors."""
    design = np.column_stack([np.ones(len(y)), x])
    beta, *_ = np.linalg.lstsq(design, y, rcond=None)
    resid = y - design @ beta
    dof = len(y) - design.shape[1]
    if dof <= 0:
        raise SystemExit(f"only {len(y)} stocks left after filtering; the fit needs more")
    s2 = float(resid @ resid) / dof
    se = np.sqrt(np.diag(s2 * np.linalg.inv(design.T @ design)))
    r2 = 1 - float(resid @ resid) / float(((y - y.mean()) ** 2).sum())
    names = ["a", "b_log_median_day", "c_log_volatility", "d_log_price"]
    return {
        "coef": dict(zip(names, np.round(beta, 6).tolist(), strict=True)),
        "se": dict(zip(names, np.round(se, 6).tolist(), strict=True)),
        "r2": round(r2, 4),
        "resid_sd": round(float(np.sqrt(s2)), 4),
        "n": int(len(y)),
    }


def predict(coef: dict, median_day, volatility, price):
    return np.exp(
        coef["a"]
        + coef["b_log_median_day"] * np.log(median_day)
        + coef["c_log_volatility"] * np.log(volatility)
        + coef["d_log_price"] * np.log(price)
    )


def fit_window(books: pd.DataFrame, liquidity: pd.DataFrame, window: str) -> tuple[dict, list]:
    s = per_stock(books, window).merge(liquidity, on="symbol", how="inner")
    s = s[(s["median_day"] > 0) & (s["volatility"] > 0) & (s["spread_bps"] > 0) & (s["mid"] > 0)]
    s = s.dropna(subset=["median_day", "volatility", "spread_bps", "mid"])
    x = np.column_stack([np.log(s["median_day"]), np.log(s["volatility"]), np.log(s["mid"])])
    spread = least_squares(np.log(s["spread_bps"].to_numpy()), x)
    depth = None
    deep = s[s["depth"] > 0]
    if len(deep) > 4:
        xd = np.column_stack(
            [np.log(deep["median_day"]), np.log(deep["volatility"]), np.log(deep["mid"])]
        )
        depth = least_squares(np.log(deep["depth"].to_numpy()), xd)
    s = s.assign(spread_fit=predict(spread["coef"], s["median_day"], s["volatility"], s["mid"]))
    groups = []
    if "group" in s.columns:
        g = s.groupby("group").agg(
            stocks=("symbol", "size"),
            spread_bps_measured=("spread_bps", "median"),
            spread_bps_fitted=("spread_fit", "median"),
            depth_five_levels_crore=("depth", lambda v: float(np.median(v)) / 1e7),
            median_day_crore=("median_day", lambda v: float(np.median(v)) / 1e7),
        )
        g = g.sort_values("median_day_crore", ascending=False).round(3)
        groups = g.reset_index().to_dict(orient="records")
    return {"spread": spread, "depth": depth}, groups


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("books", type=Path)
    p.add_argument("liquidity", type=Path)
    p.add_argument("--out", type=Path, default=Path("spread_fit.json"))
    args = p.parse_args(argv)

    books = read(args.books)
    books["time"] = pd.to_datetime(books["time"])
    liquidity = read(args.liquidity)
    print(f"{len(books):,} snapshots of {books['symbol'].nunique():,} stocks", flush=True)

    fits, groups = {}, {}
    for window in WINDOWS:
        fits[window], groups[window] = fit_window(books, liquidity, window)
        f = fits[window]["spread"]
        print(
            f"  {window:<5} window: {f['n']:,} stocks, R2 {f['r2']}, "
            f"b {f['coef']['b_log_median_day']:+.3f}, c {f['coef']['c_log_volatility']:+.3f}, "
            f"d {f['coef']['d_log_price']:+.3f}",
            flush=True,
        )

    days = sorted({str(d) for d in books["time"].dt.date})
    out = {
        "days": days,
        "windows": {w: {"from": lo, "to": hi} for w, (lo, hi) in WINDOWS.items()},
        "fits": fits,
        "by_group": groups,
    }
    args.out.write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
