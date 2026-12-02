"""Population by sex for Türkiye and its provinces."""

from __future__ import annotations

import re
from collections.abc import Iterable
from io import StringIO

import pandas as pd

from tuik import _cache, _fetch
from tuik._http import BASE
from tuik._text import parse_tr_int, tr_fold
from tuik._validate import check_age_total, check_male_female, check_provinces_sum
from tuik.errors import TuikResponseError
from tuik.provinces import canonical_from_tuik, resolve_provinces

_PAGE = "CinsiyeteGoreNufus"
_SOURCE_URL = f"{BASE}/?value={_PAGE}"
_HEADER = ["Yıl", "Düzey", "Toplam Nüfus", "Erkek Nüfus", "Kadın Nüfus"]
_COLUMNS = ["year", "level", "province_code", "province", "total", "male", "female"]
_COUNTRY_KEY = "population-turkiye"
_PROVINCE_KEY = "population-hepsi"


_AGE_PAGE = "YasGrubunaGoreNufus"
_AGE_SOURCE_URL = f"{BASE}/?value={_AGE_PAGE}"
_AGE_HEADER = ["Yıl", "Yaş Grubu", "Toplam", "Erkek", "Kadın"]
_AGE_COLUMNS = ["year", "age_group", "age_min", "total", "male", "female"]
_AGE_KEY = "population-age"
_RANGE = re.compile(r"^(\d+)-\d+$")
_OPEN = re.compile(r"^(\d+)\+$")


def _number(cell: str) -> int:
    try:
        value = parse_tr_int(cell)
    except ValueError:
        raise TuikResponseError(f"Population table contains an invalid number: {cell!r}") from None
    if value < 0:
        raise TuikResponseError(f"Population table contains an invalid number: {cell!r}")
    return value


def _year(cell: str) -> int:
    if not cell.strip().isdigit():
        raise TuikResponseError(f"Population table contains an invalid year: {cell!r}")
    return int(cell)


def _read_table(html: str, header: list[str], what: str) -> pd.DataFrame:
    try:
        tables = pd.read_html(
            StringIO(html),
            keep_default_na=False,
            converters={i: str for i in range(len(header))},
        )
    except ValueError:
        raise TuikResponseError(f"{what} response contains no table") from None
    raw = tables[0]
    if list(raw.columns) != header:
        raise TuikResponseError(
            f"Unexpected {what.lower()} table header {list(raw.columns)!r}, expected {header!r}"
        )
    if raw.empty:
        raise TuikResponseError(f"{what} table has no rows")
    return raw


def _reject_duplicates(keys: list[tuple[int, str]], what: str) -> None:
    seen: set[tuple[int, str]] = set()
    for key in keys:
        if key in seen:
            raise TuikResponseError(f"{what} table has duplicate rows for {key[0]} {key[1]!r}")
        seen.add(key)


def _parse(html: str, level: str) -> pd.DataFrame:
    raw = _read_table(html, _HEADER, "Population")
    names: dict[str, tuple[int | None, str]] = {}
    for name in raw["Düzey"].unique():
        if level == "country":
            if tr_fold(name) != "turkiye":
                raise TuikResponseError(
                    f"Country population table has Düzey {name!r}, expected 'TÜRKİYE'"
                )
            names[name] = (None, "Türkiye")
        else:
            names[name] = canonical_from_tuik(name)
    _reject_duplicates(
        [(_year(y), n.strip()) for y, n in zip(raw["Yıl"], raw["Düzey"])], "Population"
    )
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
    df: pd.DataFrame = pd.DataFrame.from_records(records, columns=_COLUMNS)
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
    df, retrieved_at = _fetch.get_parsed(
        key,
        lambda: _fetch._client().fetch_table(_PAGE, value),
        lambda html: _parse(html, level),
        refresh=refresh,
    )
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


def _parse_age(html: str) -> tuple[pd.DataFrame, dict[int, tuple[int, int, int]]]:
    raw = _read_table(html, _AGE_HEADER, "Population by age")
    _reject_duplicates(
        [(_year(y), g.strip()) for y, g in zip(raw["Yıl"], raw["Yaş Grubu"])], "Population by age"
    )
    records: list[tuple[int, str, int | None, int, int, int]] = []
    totals: dict[int, tuple[int, int, int]] = {}
    for y, g, t, m, f in raw.itertuples(index=False):
        year, label = _year(y), g.strip()
        nums = (_number(t), _number(m), _number(f))
        if label == "TOPLAM":
            totals[year] = nums
        elif label == "BİLİNMEYEN":
            if any(nums):
                records.append((year, "unknown", None, *nums))
        elif match := _RANGE.match(label) or _OPEN.match(label):
            records.append((year, label, int(match.group(1)), *nums))
        else:
            raise TuikResponseError(f"Population table contains an unexpected age group: {g!r}")
    missing = sorted({r[0] for r in records} - set(totals))
    if missing or not totals:
        raise TuikResponseError(f"Population by age table has no TOPLAM row for year(s) {missing}")
    df = pd.DataFrame.from_records(records, columns=_AGE_COLUMNS)
    for c in ("year", "total", "male", "female"):
        df[c] = df[c].astype("int64")
    df["age_min"] = df["age_min"].astype("Int64")
    return df, totals


def population_by_age(
    year: None | int | Iterable[int] = None,
    refresh: bool = False,
) -> pd.DataFrame:
    """Türkiye population by sex and age group, by year.

    Rows are ordered by ``year`` and then ``age_min``; a non-zero unknown-age
    group is kept as ``age_group="unknown"`` (``age_min`` missing) and sorted
    last within its year; all-zero unknown rows are dropped.
    """
    (df, totals), retrieved_at = _fetch.get_parsed(
        _AGE_KEY,
        lambda: _fetch._client().fetch_table(_AGE_PAGE, "0"),
        _parse_age,
        refresh=refresh,
    )
    check_age_total(df, totals)
    df = _fetch.filter_years(df, year)
    df = df.sort_values(["year", "age_min"], na_position="last")
    return _fetch.attach_attrs(df.reset_index(drop=True), _AGE_SOURCE_URL, retrieved_at)
