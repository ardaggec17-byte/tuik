"""``start``/``end`` date ranges shared by every data function."""

from __future__ import annotations

import contextvars
import datetime
import re
from typing import Literal, cast

import pandas as pd

from tuik._fetch import is_int
from tuik._warn import warn
from tuik.errors import TuikDataWarning

Frequency = Literal["annual", "monthly"]
Bound = int | pd.Timestamp
RangeArg = int | str | datetime.date | None

# The years a data function was asked for, so a download can ask for no more.
_YEARS: contextvars.ContextVar[tuple[int | None, int | None] | None] = contextvars.ContextVar(
    "tuik_years", default=None
)


def requested_years() -> tuple[int | None, int | None] | None:
    """The first and last year of the ``start``/``end`` being served, if any."""
    return _YEARS.get()


def years_of(lo: Bound | None, hi: Bound | None) -> tuple[int | None, int | None]:
    def year(b: Bound | None) -> int | None:
        return None if b is None else (b if isinstance(b, int) else b.year)

    return year(lo), year(hi)


_MONTH = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
_YEAR = re.compile(r"^\d{4}$")


def _bound(value: object, frequency: Frequency, name: str, is_end: bool) -> Bound | None:
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        if _YEAR.match(value):
            value = int(value)  # "2020" means the year 2020
    if isinstance(value, datetime.date):  # also datetime.datetime and pd.Timestamp
        if frequency == "annual":
            return value.year
        return pd.Timestamp(year=value.year, month=value.month, day=1)
    if is_int(value):
        year = int(cast(int, value))
        if frequency == "annual":
            return year
        first: pd.Timestamp = pd.Timestamp(year=year, month=12 if is_end else 1, day=1)
        return first
    if frequency == "annual":
        if isinstance(value, str):
            raise ValueError(f"{name} must be a year such as 2020 for annual data, not {value!r}")
        raise TypeError(f"{name} must be a year such as 2020 for annual data, not {value!r}")
    if isinstance(value, str):
        match = _MONTH.match(value)
        if match is None:
            raise ValueError(
                f"{name} must be a year (2020) or a month ('2020-07') for monthly data, "
                f"not {value!r}"
            )
        month: pd.Timestamp = pd.Timestamp(
            year=int(match.group(1)), month=int(match.group(2)), day=1
        )
        return month
    raise TypeError(
        f"{name} must be a year (2020), a month ('2020-07') or a date for monthly data, "
        f"not {value!r}"
    )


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
