"""Population by sex for Türkiye and its provinces."""

from __future__ import annotations

from collections.abc import Iterable
from io import StringIO

import pandas as pd

from tuik import _cache, _fetch
from tuik._http import BASE
from tuik._text import parse_tr_int
from tuik._validate import check_male_female, check_provinces_sum
from tuik.errors import TuikResponseError
from tuik.provinces import canonical_from_tuik, resolve_provinces

_PAGE = "CinsiyeteGoreNufus"
_SOURCE_URL = f"{BASE}/?value={_PAGE}"
_HEADER = ["Yıl", "Düzey", "Toplam Nüfus", "Erkek Nüfus", "Kadın Nüfus"]
_COLUMNS = ["year", "level", "province_code", "province", "total", "male", "female"]
_COUNTRY_KEY = "population-turkiye"
_PROVINCE_KEY = "population-hepsi"


def _number(cell: str) -> int:
    try:
        return parse_tr_int(cell)
    except ValueError:
        raise TuikResponseError(f"Population table contains an invalid number: {cell!r}") from None


def _year(cell: str) -> int:
    if not cell.strip().isdigit():
        raise TuikResponseError(f"Population table contains an invalid year: {cell!r}")
    return int(cell)


def _parse(html: str, level: str) -> pd.DataFrame:
    try:
        tables = pd.read_html(
            StringIO(html),
            keep_default_na=False,
            converters={i: str for i in range(len(_HEADER))},
        )
    except ValueError:
        raise TuikResponseError("Population response contains no table") from None
    raw = tables[0]
    if list(raw.columns) != _HEADER:
        raise TuikResponseError(
            f"Unexpected population table header {list(raw.columns)!r}, expected {_HEADER!r}"
        )
    if raw.empty:
        raise TuikResponseError("Population table has no rows")
    names: dict[str, tuple[int | None, str]] = {}
    for name in raw["Düzey"].unique():
        names[name] = (None, "Türkiye") if level == "country" else canonical_from_tuik(name)
    records = [
        (
            _year(y),
            level,
            names[n][0],
            names[n][1],
            _number(t),
            _number(m),
            _number(f),
        )
        for y, n, t, m, f in raw.itertuples(index=False)
    ]
    df = pd.DataFrame.from_records(records, columns=_COLUMNS)
    for c in ("year", "total", "male", "female"):
        df[c] = df[c].astype("int64")
    df["province_code"] = df["province_code"].astype("Int64")
    return df


def population(
    province: None | str | int | Iterable[str | int] = None,
    year: None | int | Iterable[int] = None,
    refresh: bool = False,
) -> pd.DataFrame:
    """Population by sex, by year.

    ``province=None`` returns the Türkiye total only; ``"all"`` returns every
    province (as it existed in each year, abolished ones with a missing
    ``province_code``); a province or list of provinces selects those, matched
    by plate code. Years without data (e.g. between censuses) have no rows.
    """
    country = province is None
    codes: list[int] | None = None
    if not country and not (isinstance(province, str) and province.strip().lower() == "all"):
        codes = resolve_provinces(province)

    if country:
        key, value, level = _COUNTRY_KEY, "", "country"
    else:
        key, value, level = _PROVINCE_KEY, "Hepsi", "province"
    payload, retrieved_at = _fetch.get_raw(
        key, lambda: _fetch._client().fetch_table(_PAGE, value), refresh=refresh
    )
    df = _parse(payload, level)
    check_male_female(df)
    if not country:
        cached = _cache.read(_COUNTRY_KEY)
        if cached is not None:
            check_provinces_sum(df, _parse(cached.payload, "country"))

    if codes is not None:
        df = df[df["province_code"].isin(codes)]
    df = _fetch.filter_years(df, year)
    df = df.sort_values(["year", "province_code", "province"], na_position="last")
    return _fetch.attach_attrs(df.reset_index(drop=True), _SOURCE_URL, retrieved_at)
