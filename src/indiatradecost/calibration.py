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

import copy
import json
import os
from functools import lru_cache
from importlib import resources
from pathlib import Path

WINDOWS = ("open", "day")
ENV_VAR = "INDIATRADECOST_CALIBRATION"
DEFAULT_MINUTES = 30


def calibration_file() -> dict:
    """A copy of the calibration in force: your own file if `INDIATRADECOST_CALIBRATION` names
    one, else the file that ships with the package. Changing the copy changes nothing else."""
    return copy.deepcopy(_raw())


def spread_fit(window: str = "open") -> dict:
    """The spread fit for a window: its coefficients, standard errors, R squared and count."""
    return copy.deepcopy(_fit("spread", window))


def depth_fit(window: str = "open") -> dict:
    """The five level depth fit for a window, in rupees resting on one side."""
    return copy.deepcopy(_fit("depth", window))


def impact_fit(minutes: int | None = None) -> dict:
    """The impact fit at one window length in minutes, by default the calibration's own: Y, its
    standard error and the fit's other figures."""
    return copy.deepcopy(_impact(minutes))


def by_group(window: str = "open") -> list[dict]:
    """The measured and fitted medians by size group, largest group first, or none if the
    calibration in use has no such table."""
    _check_window(window)
    return copy.deepcopy(_raw().get("by_group", {}).get(window, []))


def measured_on() -> dict:
    """What the fits were measured on: the days, the books and the universe."""
    return copy.deepcopy(_raw().get("measured_on", {}))


def fitted_minutes() -> tuple[int, ...]:
    """The window lengths the impact coefficient was fitted at."""
    return tuple(sorted(int(m) for m in _raw()["impact"]["minutes"]))


def default_minutes() -> int:
    """The impact window the calibration in use names as its default, else 30 minutes."""
    return int(_raw()["impact"].get("default_minutes", DEFAULT_MINUTES))


def own_file() -> str | None:
    """The path of your own calibration file when one is in use, else None."""
    return os.environ.get(ENV_VAR) or None


def _raw() -> dict:
    """The calibration in force, shared and not to be changed: the package reads from it."""
    own = own_file()
    return _own(own) if own else _shipped()


@lru_cache(maxsize=1)
def _shipped() -> dict:
    text = resources.files(__package__).joinpath("calibration.json").read_text()
    return _checked(json.loads(text), "the shipped calibration")


@lru_cache(maxsize=4)
def _own(path: str) -> dict:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"{ENV_VAR} points at {path}, which is not a file")
    try:
        data = json.loads(p.read_text())
    except json.JSONDecodeError as err:
        raise ValueError(f"{path} is not a calibration file: {err}") from None
    return _checked(data, path)


def _checked(data: object, name: str) -> dict:
    """The parts every calibration needs: a spread fit and Y with its standard error."""
    problem = None
    if not isinstance(data, dict):
        problem = "it does not hold a calibration"
    elif not isinstance(data.get("spread"), dict) or not data["spread"]:
        problem = "it has no spread fit"
    elif not isinstance(data.get("impact"), dict) or not data["impact"].get("minutes"):
        problem = "it has no impact fit"
    else:
        for minutes, fit in data["impact"]["minutes"].items():
            if not isinstance(fit, dict) or "Y" not in fit or "se" not in fit:
                problem = f"its {minutes} minute impact fit lacks Y or its standard error"
                break
    if problem:
        raise ValueError(f"{name} cannot be used: {problem}")
    return data


def _fit(kind: str, window: str) -> dict:
    _check_window(window)
    fits = _raw().get(kind, {})
    if window not in fits:
        raise ValueError(f"the calibration in use has no {kind} fit for the {window} window")
    return fits[window]


def _impact(minutes: int | None) -> dict:
    fits = _raw()["impact"]["minutes"]
    key = str(default_minutes() if minutes is None else int(minutes))
    if key not in fits:
        raise ValueError(f"no impact fit at {key} minutes; fitted at {fitted_minutes()}")
    return fits[key]


def _check_window(window: str) -> None:
    if window not in WINDOWS:
        raise ValueError(f"window must be one of {', '.join(WINDOWS)}, not {window!r}")
