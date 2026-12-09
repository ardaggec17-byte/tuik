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
from tuik._entry import data_function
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

UNEMPLOYMENT_FLOW = "DF_ISGUCU_AYLIK_TEMEL_ISGUCU_C"
_UNEMPLOYMENT_KEY = "sdmx-isgucu-aylik-temel"
# Narrow series key, verified live on 2026-12-04 (12 series instead of the whole dataflow).
_UNEMPLOYMENT_QUERY = "TR.M.ISGI_TIG.2+3+4+6+7+8.Y_GE15.N+S._T._Z."
_UNEMPLOYMENT_FIXED = {
    "REF_AREA": "TR",
    "FREQ": "M",
    "INDICATOR": "ISGI_TIG",
    "TEMEL_YAS": "Y_GE15",
    "SEX": "_T",
    "FIIL_CALISMA_SURE": "_Z",
}
_UNEMPLOYMENT_COLUMNS: dict[_sdmx.VaryKey, str] = {
    ("8", "N"): "unemployment_rate",
    ("8", "S"): "unemployment_rate_sa",
    ("7", "N"): "employment_rate",
    ("7", "S"): "employment_rate_sa",
    ("6", "N"): "participation_rate",
    ("6", "S"): "participation_rate_sa",
    ("2", "N"): "labour_force",
    ("3", "N"): "employed",
    ("4", "N"): "unemployed",
}
_COUNTS = ("labour_force", "employed", "unemployed")
_RATES = tuple(c for c in _UNEMPLOYMENT_COLUMNS.values() if c not in _COUNTS)
_UNEMPLOYMENT_NOTE = (
    "TÜİK changed the Labour Force Survey methodology in 2021; "
    "see TÜİK metadata before comparing across 2021"
)
_SUM_TOLERANCE = 2
_UNEMPLOYMENT_RATE_TOLERANCE = 0.15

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
        warn(
            f"TÜİK API key problem ({problem}); using cached data from {date}. "
            f"Set a valid key in {_sdmx.KEY_ENV}: {_sdmx.README_URL}",
            UserWarning,
        )
        return parse(entry.payload), entry.retrieved_at


def _frame(
    series: dict[_sdmx.VaryKey, pd.Series], columns: dict[_sdmx.VaryKey, str], url: str
) -> pd.DataFrame:
    missing = [k for k in columns if k not in series]
    if missing:
        raise TuikResponseError(f"SDMX response lacks series {missing} (from {url})")
    if all(series[k].empty for k in columns):
        raise TuikResponseError(f"SDMX response contains no observations (from {url})")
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


@data_function("monthly", "2005-01 – 2026-11")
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


def _to_counts(df: pd.DataFrame) -> None:
    """Thousand-person counts as Int64; non-integers become <NA> with a warning."""
    bad: list[tuple[int, str]] = []
    for column in _COUNTS:
        values = df[column]
        rounded = values.round()
        off = values.notna() & ((values - rounded).abs() > 1e-6)
        bad += [
            _label(d, f"{column} {v}") for d, v in zip(df["date"][off], values[off], strict=True)
        ]
        df[column] = rounded.where(~off).astype("Int64")
    _report("counts_are_integers", bad)


@data_function("monthly", "2005-01 – 2026-10")
@collects_stale
def unemployment(refresh: bool = False) -> pd.DataFrame:
    """Monthly labour force indicators for Türkiye (age 15+, both sexes), January 2005 onward.

    Columns: ``date`` (first day of the month); ``unemployment_rate``,
    ``employment_rate`` and ``participation_rate`` in percent, each also
    seasonally adjusted (``_sa``); ``labour_force``, ``employed`` and
    ``unemployed`` in thousand persons (not seasonally adjusted). One row per month.

    Needs your own free TÜİK API key in the ``TUIK_API_KEY`` environment
    variable; without one a ``TuikAuthError`` explains how to get it. Data is
    cached for 7 days; ``refresh=True`` downloads it again.
    """
    url = _url(UNEMPLOYMENT_FLOW, _UNEMPLOYMENT_QUERY)

    def parse(payload: str) -> pd.DataFrame:
        series = _sdmx.select(
            _sdmx.parse_generic(payload, url),
            _UNEMPLOYMENT_FIXED,
            ("ISGUCU_GOSTERGE", "SEASONAL_ADJUST"),
            url,
        )
        return _frame(series, _UNEMPLOYMENT_COLUMNS, url)

    df, retrieved_at = _get(
        _UNEMPLOYMENT_KEY, UNEMPLOYMENT_FLOW, _UNEMPLOYMENT_QUERY, refresh, parse
    )
    _to_counts(df)
    _check_contiguous(df)
    dates = list(pd.DatetimeIndex(df["date"]))
    rates = df[list(_RATES)]
    outside = rates.lt(0) | rates.gt(100)
    _report(
        "rates_in_range",
        [
            _label(dates[i], f"{c} {rates[c].iloc[i]}")
            for c in _RATES
            for i in outside[c].to_numpy().nonzero()[0]
        ],
    )
    lf, emp, un = (df[c].astype("float64").to_numpy() for c in _COUNTS)
    _report(
        "labour_force_sum",
        [
            _label(dates[i], f"{lf[i]:.0f} vs {emp[i] + un[i]:.0f}")
            for i in (abs(lf - (emp + un)) > _SUM_TOLERANCE).nonzero()[0]
        ],
    )
    published = df["unemployment_rate"].to_numpy()
    implied = un / lf * 100
    _report(
        "unemployment_rate_matches_counts",
        [
            _label(dates[i], f"published {published[i]} vs {implied[i]:.2f}")
            for i in (abs(published - implied) > _UNEMPLOYMENT_RATE_TOLERANCE).nonzero()[0]
        ],
    )
    units = {c: ("thousand persons" if c in _COUNTS else "percent") for c in df.columns[1:]}
    return _finish(df, url, retrieved_at, UNEMPLOYMENT_FLOW, units, _UNEMPLOYMENT_NOTE)
