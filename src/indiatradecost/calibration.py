"""The fitted coefficients, and where they came from.

These numbers are our own measurement, not anybody's published rate. They were fitted on our own
recording of the NSE order book, taken from Angel One's market data feed: every update of the best
five bids and offers, the last trade and the day's volume, for the month's 500 most traded stocks,
on the 17 sessions from 11 Nov to 4 Dec 2026.

The recorded books and ticks are not published. What is published is the fits, their standard
errors and the medians by size group, each of which covers a hundred stocks or more and names
none. `fit/` holds the code that produced them, reading plain files: run on our recording, it
rebuilds this file byte for byte, and run on yours, it fits the same model to your own data.

A fit on 17 sessions over four weeks is still a thin base. Treat the coefficients as a starting point,
check them against your own fills, and refit when you can. To use a file of your own, set
`INDIATRADECOST_CALIBRATION` to its path.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from importlib import resources
from pathlib import Path

WINDOWS = ("open", "day")


ENV_VAR = "INDIATRADECOST_CALIBRATION"


def calibration_file() -> dict:
    """The calibration in force: your own file if `INDIATRADECOST_CALIBRATION` names one."""
    own = os.environ.get(ENV_VAR)
    return _own(own) if own else _shipped()


@lru_cache(maxsize=1)
def _shipped() -> dict:
    text = resources.files(__package__).joinpath("calibration.json").read_text()
    return json.loads(text)


@lru_cache(maxsize=4)
def _own(path: str) -> dict:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"{ENV_VAR} points at {path}, which is not a file")
    return json.loads(p.read_text())


def spread_fit(window: str = "open") -> dict:
    """The spread fit for a window: its coefficients, standard errors, R squared and count."""
    return _fit("spread", window)


def depth_fit(window: str = "open") -> dict:
    """The five level depth fit for a window, in rupees resting on one side."""
    return _fit("depth", window)


def impact_fit(minutes: int = 30) -> dict:
    """The impact fit at one window length in minutes: Y, its standard error and the shape."""
    fits = calibration_file()["impact"]["minutes"]
    key = str(int(minutes))
    if key not in fits:
        raise ValueError(f"no impact fit at {minutes} minutes; fitted at {_minutes()}")
    return fits[key]


def by_group(window: str = "open") -> list[dict]:
    """The measured and fitted medians by size group, largest group first."""
    _check_window(window)
    return calibration_file().get("by_group", {}).get(window, [])


def measured_on() -> dict:
    """What the fits were measured on: the days, the books and the universe."""
    return calibration_file()["measured_on"]


def fitted_minutes() -> tuple[int, ...]:
    """The window lengths the impact coefficient was fitted at."""
    return _minutes()


def _fit(kind: str, window: str) -> dict:
    _check_window(window)
    fits = calibration_file().get(kind, {})
    if window not in fits:
        raise ValueError(f"the calibration in use has no {kind} fit for the {window} window")
    return fits[window]


def own_file() -> str | None:
    """The path of your own calibration file when one is in use, else None."""
    return os.environ.get(ENV_VAR) or None


def _check_window(window: str) -> None:
    if window not in WINDOWS:
        raise ValueError(f"window must be one of {', '.join(WINDOWS)}, not {window!r}")


def _minutes() -> tuple[int, ...]:
    return tuple(sorted(int(m) for m in calibration_file()["impact"]["minutes"]))
