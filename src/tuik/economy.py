"""Monthly national inflation (CPI) and labour force series from TÜİK's SDMX service.

These functions need the user's own free TÜİK API key in ``TUIK_API_KEY``; see
``tuik._sdmx.MISSING_KEY_MESSAGE``. Every other ``tuik`` function works without it.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import TypeVar

import pandas as pd

from tuik import _cache, _fetch, _sdmx
from tuik._fetch import collects_stale
from tuik._validate import _report
from tuik._warn import warn
from tuik.errors import TuikAuthError, TuikResponseError

SOURCE = "TÜİK – Veri Portalı (SDMX)"
INFLATION_FLOW = "DF_TUFE_SDMX_TT10"
_INFLATION_KEY = "sdmx-tufe-tt10"
_INFLATION_FIXED = {
    "REF_AREA": "TR",
    "FREQ": "M",
    "SINIFLAMA_DUZEYI": "TUFE",
    "OZEL_KAPSAM_TUFE": "_Z",
    "BASE_PER": "2025",
    "COICOP_1999": "_Z",
    "COICOP_2018": "0",
    "INDICATOR": "F_TFE",
}
_INFLATION_COLUMNS: dict[_sdmx.VaryKey, str] = {
    "1": "cpi",
    "2": "monthly_change",
    "3": "ytd_change",
    "4": "annual_change",
    "5": "annual_avg_change",
}
_INFLATION_NOTE = (
    "Index base 2025=100 from January 2026; earlier months are TÜİK's chained "
    "back-series. Rates of change are as published."
)
_RATE_TOLERANCE = 0.05

_T = TypeVar("_T")


def _url(dataflow: str, query: str) -> str:
    return f"{_sdmx.DATA_BASE}/TR,{dataflow},1.0/{query}"


def _get(
    key: str, dataflow: str, query: str, refresh: bool, parse: Callable[[str], _T]
) -> tuple[_T, datetime]:
    """Cached download of one dataflow, parsed before caching.

    A missing or rejected API key falls back to any cached copy (with a warning)
    unless ``refresh`` was requested; with no copy the ``TuikAuthError`` propagates.
    """
    try:
        return _fetch.get_parsed(
            key, lambda: _sdmx._client().fetch_data(dataflow, query), parse, refresh=refresh
        )
    except TuikAuthError as exc:
        entry = None if refresh else _cache.read(key)
        if entry is None:
            raise
        problem = str(exc).splitlines()[0]
        date = entry.retrieved_at.date().isoformat()
        warn(f"TÜİK API key problem ({problem}); using cached data from {date}.", UserWarning)
        return parse(entry.payload), entry.retrieved_at


def _frame(
    series: dict[_sdmx.VaryKey, pd.Series], columns: dict[_sdmx.VaryKey, str], url: str
) -> pd.DataFrame:
    missing = [k for k in columns if k not in series]
    if missing:
        raise TuikResponseError(f"SDMX response lacks series {missing} (from {url})")
    df = pd.DataFrame({name: series[k] for k, name in columns.items()}).sort_index()
    df.index.name = "date"
    out: pd.DataFrame = df.reset_index()
    return out


def _label(date: pd.Timestamp, detail: str) -> tuple[int, str]:
    return int(date.year), f"{date:%Y-%m} {detail}"


def _check_contiguous(df: pd.DataFrame) -> None:
    dates = pd.DatetimeIndex(df["date"])
    full = pd.date_range(dates.min(), dates.max(), freq="MS")
    _report("months_contiguous", [_label(d, "missing") for d in full.difference(dates)])


def _check_rate(df: pd.DataFrame, column: str, lag: int, check: str) -> None:
    cpi = df.set_index("date")["cpi"]
    earlier = pd.DatetimeIndex(df["date"]) - pd.DateOffset(months=lag)  # calendar, not row, lag
    previous = cpi.reindex(earlier).to_numpy()
    computed = pd.Series((cpi.to_numpy() / previous - 1) * 100, index=df.index)
    diff = (df[column] - computed).abs()
    bad = df[diff > _RATE_TOLERANCE]
    _report(
        check,
        [
            _label(d, f"published {p} vs {c:.2f} from index")
            for d, p, c in zip(bad["date"], bad[column], computed[bad.index], strict=True)
        ],
    )


def _finish(
    df: pd.DataFrame,
    url: str,
    retrieved_at: datetime,
    dataflow: str,
    units: dict[str, str],
    note: str,
) -> pd.DataFrame:
    df = _fetch.attach_attrs(df, url, retrieved_at)
    df.attrs["source"] = SOURCE
    df.attrs["dataflow"] = dataflow
    df.attrs["units"] = units
    df.attrs["notes"] = [note]
    return df


@collects_stale
def inflation(refresh: bool = False) -> pd.DataFrame:
    """Monthly consumer price index for Türkiye, January 2005 onward.

    Columns: ``date`` (first day of the month), ``cpi`` (index, 2025=100),
    ``monthly_change``, ``ytd_change`` (on December of the previous year),
    ``annual_change`` and ``annual_avg_change`` (twelve-month averages), all in
    percent as published by TÜİK. One row per month.

    Needs your own free TÜİK API key in the ``TUIK_API_KEY`` environment
    variable; without one a ``TuikAuthError`` explains how to get it. Data is
    cached for 7 days; ``refresh=True`` downloads it again.
    """
    url = _url(INFLATION_FLOW, "all")

    def parse(payload: str) -> pd.DataFrame:
        series = _sdmx.select(_sdmx.parse_generic(payload, url), _INFLATION_FIXED, "DEGISIM", url)
        return _frame(series, _INFLATION_COLUMNS, url)

    df, retrieved_at = _get(_INFLATION_KEY, INFLATION_FLOW, "all", refresh, parse)
    _check_contiguous(df)
    _check_rate(df, "monthly_change", 1, "monthly_change_matches_index")
    _check_rate(df, "annual_change", 12, "annual_change_matches_index")
    units = {name: "percent" for name in _INFLATION_COLUMNS.values()}
    units["cpi"] = "index, 2025=100"
    return _finish(df, url, retrieved_at, INFLATION_FLOW, units, _INFLATION_NOTE)
