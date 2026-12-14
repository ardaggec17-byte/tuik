"""``@data_function``: the shared ``start``/``end``/``save`` layer of every data function."""

from __future__ import annotations

import functools
import inspect
import os
import warnings
from collections.abc import Callable
from typing import Any, TypeVar, cast

import pandas as pd

from tuik import _range, _save

F = TypeVar("F", bound=Callable[..., Any])

_EXTRA = (
    ("start", None),
    ("end", None),
    ("save", None),
    ("csv_format", "excel"),
)

_DOC = """

    ``start``/``end`` keep rows between two dates (inclusive): a year (``2020`` or
    ``"2020"``) for annual data; a year, a month (``"2020-07"``) or a date for monthly
    data. ``save="file.xlsx"`` also writes the
    table to a file whose type follows the extension (.csv, .xlsx, .dta, .sav,
    .parquet); ``csv_format`` is ``"excel"`` (``;`` and decimal comma, the default)
    or ``"international"``."""


def data_function(
    frequency: _range.Frequency | None, coverage: str, formats: frozenset[str] | None = None
) -> Callable[[F], F]:
    """Add keyword-only ``start``, ``end``, ``save`` and ``csv_format`` to ``func``.

    Everything is validated before ``func`` runs, so a bad argument never costs a
    download. ``frequency=None`` marks data without a time axis.
    """

    def decorate(func: F) -> F:
        sig = inspect.signature(func)

        @functools.wraps(func)
        def wrapper(
            *args: Any,
            start: _range.RangeArg = None,
            end: _range.RangeArg = None,
            save: str | os.PathLike[str] | None = None,
            csv_format: str = "excel",
            **kwargs: Any,
        ) -> Any:
            ranged = start is not None or end is not None
            lo = hi = None
            if ranged:
                if frequency is None:
                    raise TypeError(
                        f"{func.__name__}() has no time axis; start/end are not supported"
                    )
                lo, hi = _range.check_range(start, end, frequency)
                given = sig.bind_partial(*args, **kwargs).arguments
                if given.get("year") is not None:
                    raise ValueError("use either year or start/end, not both")
                if given.get("format") == "matrix":
                    raise ValueError("matrix format needs a single year; use year=")
            plan = _save.prepare(save, csv_format, formats)
            token = _range._YEARS.set(_range.years_of(lo, hi) if ranged else None)
            try:
                df: pd.DataFrame = func(*args, **kwargs)
            finally:
                _range._YEARS.reset(token)
            if ranged and frequency is not None:
                df = _range.apply_range(df, lo, hi, frequency, coverage)
            if plan is not None:
                try:
                    _save.write(df, plan)
                except OSError as exc:
                    # keep the downloaded table; the usual cause is a file open in Excel
                    warnings.warn(
                        f"{plan.path} could not be written ({type(exc).__name__}: "
                        f"{exc.strerror or exc}); it may be open in Excel. Close it and call "
                        f"again with save=; the table is still returned.",
                        UserWarning,
                        stacklevel=2,
                    )
            return df

        extra = [
            inspect.Parameter(name, inspect.Parameter.KEYWORD_ONLY, default=default)
            for name, default in _EXTRA
        ]
        new_sig = sig.replace(parameters=[*sig.parameters.values(), *extra])
        setattr(wrapper, "__signature__", new_sig)  # noqa: B010
        setattr(wrapper, "__tuik_entry__", {"frequency": frequency, "coverage": coverage})  # noqa: B010
        if wrapper.__doc__ and frequency is not None:
            wrapper.__doc__ = wrapper.__doc__.rstrip() + _DOC
        return cast(F, wrapper)

    return decorate
