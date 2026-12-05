"""Fit the square root impact rule's coefficient on your own recording.

    python fit_impact.py updates.parquet liquidity.csv --out impact_fit.json

This is the code that produced the package's impact fit, with one change: it reads plain files
instead of our recorder's folders. Run on our recording, it reproduces the shipped numbers
exactly. See README.md in this folder for what the two files must hold, and for what the fit does
and does not measure.

Each row is one update of a stock's book: the best bid and offer, the last trade price and the
day's traded volume so far. A rise in volume between two updates of a stock is a trade of that
many shares at the last price. It is signed a buy at or above the offer standing just before it,
a sale at or below the bid, otherwise by the side of the middle, otherwise by the tick rule.
Only continuous trading counts, 09:15 to 15:15. Net buying is added up over clock windows from
09:15, and the move of the middle over each window is fitted as

    move / volatility = Y x sign(net buying) x sqrt(|net buying| / median day)

by least squares through zero, with each stock day as one cluster for the standard error.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from fit_spread import ist, liquidity_table

WINDOWS = (1, 5, 15, 30, 60, 120, 360)
OPEN, CLOSE = 9 * 60 + 15, 15 * 60 + 15  # minutes from midnight, IST
BINS = np.logspace(-6, -1, 21)
NEEDED = ["time", "symbol", "bid1", "ask1", "last_price", "volume"]


def clock(t: pd.DataFrame) -> np.ndarray:
    """Seconds from midnight IST of each update."""
    when = ist(t["time"])
    return (
        when.dt.hour.to_numpy() * 3600 + when.dt.minute.to_numpy() * 60 + when.dt.second.to_numpy()
    ).astype(float) + when.dt.microsecond.to_numpy() / 1e6


def signed_trades(t: pd.DataFrame) -> pd.DataFrame:
    """One day's updates of many stocks, sorted by stock and time, to signed trades."""
    t = t.reset_index(drop=True)
    sec = clock(t)
    g = t.groupby("symbol", sort=False)
    dv = g["volume"].diff().to_numpy()
    first = t["symbol"].ne(t["symbol"].shift()).to_numpy()
    bid = t["bid1"].to_numpy(float)
    ask = t["ask1"].to_numpy(float)
    ok = (bid > 0) & (ask > bid)
    pb = np.where(first, np.nan, np.roll(np.where(ok, bid, np.nan), 1))
    pa = np.where(first, np.nan, np.roll(np.where(ok, ask, np.nan), 1))
    # the quote standing before each update: the last two-sided one, carried within a stock
    q = pd.DataFrame({"s": t["symbol"], "b": pb, "a": pa})
    q[["b", "a"]] = q.groupby("s", sort=False)[["b", "a"]].ffill()
    pb, pa = q["b"].to_numpy(), q["a"].to_numpy()
    ltp = t["last_price"].to_numpy(float)
    trade = (dv > 0) & ~first & (sec >= OPEN * 60) & (sec <= CLOSE * 60)
    pm = (pb + pa) / 2
    by_middle = np.where(ltp > pm, 1.0, np.where(ltp < pm, -1.0, 0.0))
    side = np.where(ltp >= pa, 1.0, np.where(ltp <= pb, -1.0, by_middle))
    x = pd.DataFrame(
        {
            "symbol": t["symbol"].to_numpy(),
            "sec": sec,
            "price": ltp,
            "shares": np.where(trade, dv, 0.0),
            "side": np.where(np.isnan(pm), 0.0, side),
        }
    )[trade]
    # the tick rule where the quote says nothing: above the last trade a buy, below it a sale,
    # equal to it the last sign
    last_price = x.groupby("symbol", sort=False)["price"].shift()
    tick = np.sign(x["price"] - last_price).replace(0, np.nan)
    x["tick"] = tick.groupby(x["symbol"], sort=False).ffill().fillna(0.0)
    x["side"] = np.where(x["side"] == 0, x["tick"], x["side"])
    x["value"] = x["shares"] * x["price"]
    return x.drop(columns=["tick"])


def middles(t: pd.DataFrame) -> pd.DataFrame:
    ok = (t["bid1"] > 0) & (t["ask1"] > t["bid1"])
    m = pd.DataFrame(
        {
            "symbol": t["symbol"],
            "sec": clock(t),
            "mid": (t["bid1"] + t["ask1"]) / 2,
        }
    )[ok.to_numpy()]
    return m


def windows(trades: pd.DataFrame, mids: pd.DataFrame, minutes: int, day: str) -> pd.DataFrame:
    """Net buying and the middle's move in each clock window of one day."""
    edges = np.arange(OPEN * 60, CLOSE * 60 + 1, minutes * 60, dtype=float)
    if edges[-1] < CLOSE * 60:
        edges = np.r_[edges, CLOSE * 60]
    j = np.searchsorted(edges, trades["sec"].to_numpy(), side="left") - 1
    j = np.clip(j, 0, len(edges) - 2)
    tr = trades.assign(j=j, net=trades["value"] * trades["side"])
    flow = tr.groupby(["symbol", "j"]).agg(net=("net", "sum"), gross=("value", "sum"))
    out = []
    for sym, mm in mids.groupby("symbol", sort=False):
        s = mm["sec"].to_numpy()
        v = mm["mid"].to_numpy()
        at = np.searchsorted(s, edges, side="right") - 1
        mid_at = np.where(at >= 0, v[np.clip(at, 0, None)], np.nan)
        r = np.log(mid_at[1:] / mid_at[:-1])
        out.append(pd.DataFrame({"symbol": sym, "j": np.arange(len(edges) - 1), "r": r}))
    w = pd.concat(out, ignore_index=True).merge(flow.reset_index(), on=["symbol", "j"], how="left")
    w[["net", "gross"]] = w[["net", "gross"]].fillna(0.0)
    w["day"], w["minutes"] = day, minutes
    return w


def fit_one(w: pd.DataFrame) -> dict:
    w = w.dropna(subset=["r", "x", "y"])
    s = np.sign(w["net"].to_numpy()) * np.sqrt(np.abs(w["x"].to_numpy()))
    y = w["y"].to_numpy()
    sy, ss = float((s * y).sum()), float((s * s).sum())
    Y = sy / ss
    # clustered standard error, a cluster being one stock on one day
    e = y - Y * s
    cl = pd.DataFrame({"c": w["symbol"].astype(str) + w["day"], "se": s * e}).groupby("c")["se"].sum()
    se = float(np.sqrt((cl**2).sum()) / ss)
    # the shape, in bins of |Q| / median day
    ax = np.abs(w["x"].to_numpy())
    b = np.digitize(ax, BINS)
    sy_bin = np.sign(w["net"].to_numpy()) * y
    shape = []
    for k in range(1, len(BINS)):
        sel = b == k
        if sel.sum() >= 50:
            shape.append(
                {
                    "x_mean": float(ax[sel].mean()),
                    "n": int(sel.sum()),
                    "move_mean": float(sy_bin[sel].mean()),
                    "move_se": float(sy_bin[sel].std(ddof=1) / np.sqrt(sel.sum())),
                }
            )
    pos = [r for r in shape if r["move_mean"] > 0]
    slope = None
    if len(pos) >= 3:
        lx = np.log([r["x_mean"] for r in pos])
        ly = np.log([r["move_mean"] for r in pos])
        slope = float(np.polyfit(lx, ly, 1)[0])
    return {
        "Y": round(Y, 4),
        "se": round(se, 4),
        "windows": len(w),
        "stock_days": int(cl.shape[0]),
        "log_log_slope": None if slope is None else round(slope, 3),
        "share_of_day_median": float(np.median(ax)),
        "shape": shape,
    }


def day_files(path: Path) -> list[Path]:
    if path.is_dir():
        return sorted(p for p in path.iterdir() if p.suffix in (".csv", ".parquet"))
    return [path]


def read_one(path: Path) -> pd.DataFrame:
    t = pd.read_parquet(path, columns=NEEDED) if path.suffix == ".parquet" else pd.read_csv(path)
    t = t[NEEDED]
    t["time"] = ist(t["time"])
    t["symbol"] = t["symbol"].astype(str)
    return t


def days_of(path: Path):
    """Each day's updates in turn, sorted by stock and then time, a day's rows gathered from
    every file that holds some of them. Updates of one stock at the same instant keep their
    order in the files, read in name order, which should be the order they were recorded."""
    files = day_files(path)
    holds: dict[str, list[Path]] = {}
    for f in files:
        times = ist(pd.read_parquet(f, columns=["time"])["time"]) if f.suffix == ".parquet" else ist(
            pd.read_csv(f, usecols=["time"])["time"]
        )
        for day in sorted(set(times.dt.date.astype(str))):
            holds.setdefault(day, []).append(f)
    for day in sorted(holds):
        parts = [read_one(f) for f in holds[day]]
        t = parts[0] if len(parts) == 1 else pd.concat(parts, ignore_index=True)
        t = t[t["time"].dt.date.astype(str) == day]
        yield day, t.sort_values(["symbol", "time"], kind="mergesort")


def by_day(w: pd.DataFrame, minutes: tuple[int, ...] = (5, 30, 60)) -> dict:
    """Y fitted on each day alone, from the fit's windows: how steady it is from day to day."""
    out = {}
    for day, g in w.groupby("day"):
        out[day] = {}
        for L in minutes:
            f = fit_one(g[g["minutes"] == L])
            out[day][str(L)] = {k: v for k, v in f.items() if k != "shape"}
    return out


def run(path: Path, liquidity: pd.DataFrame, minutes: tuple[int, ...] = WINDOWS,
        keep_windows: bool = False):
    print("Impact 1 of 3: signed trades and windows, day by day", flush=True)
    allw, days = [], []
    for day, t in days_of(path):
        tr = signed_trades(t)
        mids = middles(t)
        for L in minutes:
            allw.append(windows(tr, mids, L, day))
        days.append(day)
        bought = tr.loc[tr["side"] > 0, "value"].sum() / tr["value"].sum()
        print(
            f"  {day}: {len(tr):,} trades of {tr['symbol'].nunique()} stocks, "
            f"Rs {tr['value'].sum() / 1e7:,.0f} crore, {bought:.1%} of rupees signed buys",
            flush=True,
        )
    w = pd.concat(allw, ignore_index=True)

    print("Impact 2 of 3: each stock's median day and volatility", flush=True)
    a = liquidity.reindex(sorted(w["symbol"].unique()))
    w = w.merge(a[["value_med6", "vol60"]], left_on="symbol", right_index=True, how="left")
    w["x"] = w["net"] / w["value_med6"]
    w["y"] = w["r"] / w["vol60"]

    print("Impact 3 of 3: the fit for each window length", flush=True)
    fits = {}
    for L in minutes:
        f = fit_one(w[w["minutes"] == L])
        fits[str(L)] = f
        print(
            f"  {L:>3} min: Y {f['Y']:.3f} (se {f['se']:.3f}), {f['windows']:,} windows, "
            f"log log slope {f['log_log_slope']}",
            flush=True,
        )
    result = {"days": days, "windows_minutes": list(minutes), "fits": fits}
    return (result, w) if keep_windows else result


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("updates", type=Path, help="an updates file, or a folder of them, a day a file")
    p.add_argument("liquidity", type=Path)
    p.add_argument("--out", type=Path, default=Path("impact_fit.json"))
    p.add_argument("--minutes", type=int, nargs="+", default=list(WINDOWS))
    p.add_argument(
        "--by-day",
        type=Path,
        default=None,
        help="also fit Y on each day alone, at 5, 30 and 60 minutes, and write it here",
    )
    args = p.parse_args(argv)
    result, w = run(args.updates, liquidity_table(args.liquidity), tuple(args.minutes), True)
    args.out.write_text(json.dumps(result, indent=1) + "\n", newline="\n")
    print(f"wrote {args.out}")
    if args.by_day:
        days = by_day(w, tuple(m for m in (5, 30, 60) if m in args.minutes))
        args.by_day.write_text(json.dumps(days, indent=1) + "\n", newline="\n")
        ys = [d["30"]["Y"] for d in days.values() if "30" in d]
        if len(ys) > 1:
            mean = sum(ys) / len(ys)
            sd = (sum((y - mean) ** 2 for y in ys) / (len(ys) - 1)) ** 0.5
            print(
                f"  Y at 30 min day by day: {min(ys):.3f} to {max(ys):.3f}; their spread over "
                f"the square root of {len(ys)} days gives a standard error of {sd / len(ys) ** 0.5:.4f}"
            )
        print(f"wrote {args.by_day}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
