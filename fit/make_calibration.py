"""Put the two fits together into one calibration file the package can read.

    python make_calibration.py spread_fit.json impact_fit.json --about about.json --out calibration.json

This is the step that built the package's own calibration file: run on the two fits of our
recording with about-indiatradecost.json, it writes the shipped file byte for byte. The about
file holds the words that describe a recording (where, what book, which stocks) and, for a file
you publish, its licence and credit line. Leave --about out to write plain defaults.

Then point the package at the result:

    export INDIATRADECOST_CALIBRATION=/path/to/calibration.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

DEFAULT_ABOUT = {
    "licence": "",
    "credit": "",
    "venue": "NSE",
    "book": "best five bids and offers",
    "universe": "",
    "groups": "",
    "impact_fitted_on": "{stock_days} stock days",
    "median_day": "each stock's median daily rupees traded",
    "volatility": "the standard deviation of its daily log returns",
    "note": "Fitted on our own recording. The recorded books are not published.",
    "default_minutes": 30,
}
FORM = "move = Y x daily volatility x sqrt(rupees / median day rupees)"


def fit(f: dict) -> dict:
    return {"coef": f["coef"], "se": f["se"], "r2": f["r2"], "resid_sd": f["resid_sd"], "n": f["n"]}


def build(sp: dict, im: dict, about: dict) -> dict:
    a = {**DEFAULT_ABOUT, **about}
    default = str(a["default_minutes"])
    if default not in im["fits"]:
        raise SystemExit(f"the impact fit has no {default} minute window; fit it or choose another")
    stock_days = im["fits"][default]["stock_days"]
    windows = tuple(sp["fits"])
    measured_on = {
        "days": sp["days"],
        "venue": a["venue"],
        "book": a["book"],
        "universe": a["universe"],
        "groups": a["groups"],
        "stocks_in_the_spread_fit": sp["fits"][windows[0]]["spread"]["n"],
        "impact_fitted_on": a["impact_fitted_on"].format(stock_days=stock_days),
        "stock_days_in_the_impact_fit": stock_days,
        "median_day": a["median_day"],
        "volatility": a["volatility"],
        "liquidity_figures_month": sp.get("attributes_month"),
        "note": a["note"],
    }
    cal = {"version": 1}
    if a["licence"]:
        cal["licence"] = a["licence"]
    if a["credit"]:
        cal["credit"] = a["credit"]
    cal |= {
        "measured_on": measured_on,
        "windows": {w: {"from": lo, "to": hi} for w, (lo, hi) in sp["windows"].items()},
        "spread": {w: fit(sp["fits"][w]["spread"]) for w in windows},
        "depth": {w: fit(sp["fits"][w]["depth"]) for w in windows},
        "impact": {
            "form": FORM,
            "minutes": {
                m: {
                    "Y": f["Y"],
                    "se": f["se"],
                    "windows": f["windows"],
                    "stock_days": f["stock_days"],
                    "log_log_slope": f["log_log_slope"],
                    "median_share_of_a_day": round(f["share_of_day_median"], 6),
                }
                for m, f in im["fits"].items()
            },
            "default_minutes": a["default_minutes"],
        },
        "by_group": {
            w: [
                {
                    "group": r["group"],
                    "stocks": r["stocks"],
                    "spread_bps_measured": r["spread_bps"],
                    "spread_bps_fitted": r["spread_fit"],
                    "depth_five_levels_crore": r["depth_crore"],
                    "median_day_crore": r["median_day_crore"],
                    "share_of_minutes_at_one_tick": r["one_tick_share"],
                }
                for r in sorted(sp["groups"][w], key=lambda r: -r["median_day_crore"])
            ]
            for w in windows
        },
    }
    return cal


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("spread_fit", type=Path)
    p.add_argument("impact_fit", type=Path)
    p.add_argument("--about", type=Path, default=None, help="the words describing the recording")
    p.add_argument("--out", type=Path, default=Path("calibration.json"))
    args = p.parse_args(argv)
    about = json.loads(args.about.read_text()) if args.about else {}
    cal = build(json.loads(args.spread_fit.read_text()), json.loads(args.impact_fit.read_text()), about)
    args.out.write_text(json.dumps(cal, indent=1) + "\n", newline="\n")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
