"""Put the two fits together into one calibration file the package can read.

    python make_calibration.py spread_fit.json impact_fit.json --out calibration.json

Then point the package at it:

    export INDIA_COST_MODEL_CALIBRATION=/path/to/calibration.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("spread_fit", type=Path)
    p.add_argument("impact_fit", type=Path)
    p.add_argument("--out", type=Path, default=Path("calibration.json"))
    p.add_argument("--venue", default="NSE")
    p.add_argument("--book", default="best five bids and offers")
    p.add_argument("--universe", default="")
    p.add_argument("--note", default="Fitted on our own recording. The recorded books are not published.")
    p.add_argument("--default-minutes", type=int, default=30)
    args = p.parse_args(argv)

    sp = json.loads(args.spread_fit.read_text())
    im = json.loads(args.impact_fit.read_text())
    windows = tuple(sp["fits"])
    default = str(args.default_minutes)
    if default not in im["fits"]:
        raise SystemExit(f"the impact fit has no {default} minute window; fit it or pass another")

    cal = {
        "version": 1,
        "measured_on": {
            "days": sp["days"],
            "venue": args.venue,
            "book": args.book,
            "universe": args.universe,
            "stocks_in_the_spread_fit": sp["fits"][windows[0]]["spread"]["n"],
            "stock_days_in_the_impact_fit": im["fits"][default]["stock_days"],
            "liquidity_figures_month": "",
            "note": args.note,
        },
        "windows": sp["windows"],
        "spread": {w: sp["fits"][w]["spread"] for w in windows},
        "depth": {w: sp["fits"][w]["depth"] for w in windows if sp["fits"][w]["depth"]},
        "impact": {
            "form": "move = Y x daily volatility x sqrt(rupees / median day rupees)",
            "minutes": {
                m: {k: v for k, v in f.items() if k != "shape"} for m, f in im["fits"].items()
            },
            "default_minutes": args.default_minutes,
        },
        "by_group": sp.get("by_group", {}),
    }
    args.out.write_text(json.dumps(cal, indent=1) + "\n")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
