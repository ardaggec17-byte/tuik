"""``start``/``end`` date ranges shared by every data function."""

from __future__ import annotations

import re
from typing import Literal, cast

import pandas as pd

from tuik._fetch import is_int
from tuik._warn import warn
from tuik.errors import TuikDataWarning

Frequency = Literal["annual", "monthly"]
Bound = int | pd.Timestamp
RangeArg = int | str | None

_MONTH = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


def _bound(value: object, frequency: Frequency, name: str, is_end: bool) -> Bound | None:
    if value is None:
        return None
    if frequency == "annual":
        if not is_int(value):
            raise TypeError(f"{name} must be a year (int) for annual data, not {value!r}")
        return int(cast(int, value))
    if is_int(value):
        year = int(cast(int, value))
        first: pd.Timestamp = pd.Timestamp(year=year, month=12 if is_end else 1, day=1)
        return first
    if isinstance(value, str):
        match = _MONTH.match(value)
        if match is None:
            raise ValueError(f"{name} must look like 'YYYY-MM' for monthly data, not {value!r}")
        month: pd.Timestamp = pd.Timestamp(
            year=int(match.group(1)), month=int(match.group(2)), day=1
        )
        return month
    raise TypeError(f"{name} must be 'YYYY-MM' or a year (int) for monthly data, not {value!r}")


def check_range(
    start: RangeArg, end: RangeArg, frequency: Frequency
) -> tuple[Bound | None, Bound | None]:
    """Validate ``start``/``end`` and return them normalized (inclusive bounds)."""
    lo = _bound(start, frequency, "start", is_end=False)
    hi = _bound(end, frequency, "end", is_end=True)
    if lo is not None and hi is not None and lo > hi:  # type: ignore[operator,unused-ignore]
        raise ValueError(f"start {start!r} is after end {end!r}")
    return lo, hi


def apply_range(
    df: pd.DataFrame, lo: Bound | None, hi: Bound | None, frequency: Frequency, coverage: str
) -> pd.DataFrame:
    """Keep rows between ``lo`` and ``hi`` (inclusive); warn if nothing is left."""
    if lo is None and hi is None:
        return df
    column = df["year"] if frequency == "annual" else df["date"]
    mask = pd.Series(True, index=df.index)
    if lo is not None:
        mask &= column >= lo
    if hi is not None:
        mask &= column <= hi
    out: pd.DataFrame = df[mask.to_numpy()].copy()
    out.attrs = dict(df.attrs)
    if out.empty:
        shown = [b if isinstance(b, int) or b is None else b.strftime("%Y-%m") for b in (lo, hi)]
        warn(
            f"No rows between {shown[0] or '…'} and {shown[1] or '…'}; available: {coverage}",
            TuikDataWarning,
        )
    return out
