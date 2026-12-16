"""Demography: population indicators, age structure, households, marital status, foreigners."""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd

from tuik import _nip, _validate
from tuik._entry import data_function
from tuik._fetch import collects_stale
from tuik._http import BASE
from tuik.vital import topic_table

__all__ = [
    "age_dependency",
    "foreign_population",
    "households",
    "marital_status",
    "population_indicators",
]

ProvinceArg = None | str | int | Iterable[str | int]
YearArg = None | int | Iterable[int]

_AGE_GROUPS = ("0_14", "15_64", "65_plus")
_AGE_DEPENDENCY = (
    "total",
    *(f"age_{g}" for g in _AGE_GROUPS),
    "male",
    *(f"age_{g}_male" for g in _AGE_GROUPS),
    "female",
    *(f"age_{g}_female" for g in _AGE_GROUPS),
    "unknown",
    "unknown_male",
    "unknown_female",
    *(f"age_{g}_pct" for g in _AGE_GROUPS),
    "total_dependency_ratio",
    "child_dependency_ratio",
    "old_age_dependency_ratio",
)
_HOUSEHOLD_TYPES = (
    "one_person",
    "nuclear_family_plus_others",
    "single_nuclear_family",
    "multi_person_no_nuclear",
)
_STATUSES = ("never_married", "married", "divorced", "widowed", "unknown")
_SEXES = ("total", "male", "female")


@data_function("annual", "1935 – 2025")
@collects_stale
def population_indicators(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Population growth rate (per mille), density (people/km²) and median age."""
    return topic_table(
        "NufusArtisHizi",
        {
            "NufusArtisHizi": ("growth_rate",),
            "NufusYogunlugu": ("density",),
            "OrtancaYas": ("median_age", "median_age_male", "median_age_female"),
        },
        province,
        year,
        refresh,
    )


@data_function("annual", "1935 – 2025")
@collects_stale
def age_dependency(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Population by broad age group and sex, age shares and dependency ratios (%)."""

    def post(df: pd.DataFrame) -> pd.DataFrame:
        groups = {
            "total": ([f"age_{g}" for g in _AGE_GROUPS], "unknown"),
            "male": ([f"age_{g}_male" for g in _AGE_GROUPS], "unknown_male"),
            "female": ([f"age_{g}_female" for g in _AGE_GROUPS], "unknown_female"),
        }
        for total, (parts, unknown) in groups.items():
            _validate.check_parts_sum(df, [*parts, unknown], total, f"age_groups_total_{total}")
        return df

    return topic_table(
        "YasBagimlilikOrani",
        {"YasBagimlilikOrani": _AGE_DEPENDENCY},
        province,
        year,
        refresh,
        post=post,
    )


@data_function("annual", "2008 – 2025")
@collects_stale
def households(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Household count, mean household size and households by type."""

    def post(df: pd.DataFrame) -> pd.DataFrame:
        _validate.check_parts_sum(
            df, ["household_types_total"], "households", "household_types_total"
        )
        _validate.check_parts_sum(df, list(_HOUSEHOLD_TYPES), "households", "household_types_sum")
        dropped: pd.DataFrame = df.drop(columns="household_types_total")
        return dropped

    return topic_table(
        "HanehalkiSayisi",
        {
            "HanehalkiSayisi": ("households",),
            "OrtalamaHanehalkiBuyuklugu": ("mean_household_size",),
            "HanehalkiTipi": ("household_types_total", *_HOUSEHOLD_TYPES),
        },
        province,
        year,
        refresh,
        totals=("households",),
        post=post,
    )


@data_function("annual", "1935 – 2025")
@collects_stale
def marital_status(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Population by marital status and sex, in long format (``status``, ``sex``, ``count``).

    ``total`` appears as a ``status`` (all statuses) and as a ``sex`` (both sexes).
    """
    level, codes = _nip.select(province)
    df, when = _nip.load("MedeniDurum", level, refresh)
    headers = _nip.DATASETS["MedeniDurum"].header["province"][2:]
    pairs = [(status, sex) for status in ("total", *_STATUSES) for sex in _SEXES]
    names = {(s, x): f"{s}_{x}" for s, x in pairs}
    df = df.rename(columns=dict(zip(headers, (names[p] for p in pairs), strict=True)))
    for status in ("total", *_STATUSES):
        _validate.check_parts_sum(
            df,
            [names[status, "male"], names[status, "female"]],
            names[status, "total"],
            f"marital_{status}_male_female_total",
        )
    for sex in _SEXES:
        _validate.check_parts_sum(
            df,
            [names[s, sex] for s in _STATUSES],
            names["total", sex],
            f"marital_statuses_total_{sex}",
        )
    if level == "province":
        country = _nip.fresh_country("MedeniDurum")
        if country is not None:
            country = country.rename(columns=dict(zip(headers, (names[p] for p in pairs))))
            for status, sex in pairs:
                col = names[status, sex]
                _validate.check_provinces_total(df, country, col, f"{col}_provinces_total")
    parts = []
    for status in ("total", *_STATUSES):
        for sex in _SEXES:
            part = df[_nip.FIRST_COLUMNS].copy()
            part["status"] = status
            part["sex"] = sex
            part["count"] = df[names[status, sex]].astype("Int64")
            parts.append(part)
    long = pd.concat(parts, ignore_index=True)
    return _nip.finalize(long, codes, year, f"{BASE}/?value=MedeniDurum", ["MedeniDurum"], [when])


@data_function("annual", "2008 – 2025")
@collects_stale
def foreign_population(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Foreign population, total and by sex."""

    def post(df: pd.DataFrame) -> pd.DataFrame:
        _validate.check_parts_sum(df, ["male", "female"], "total", "foreign_male_female_total")
        return df

    return topic_table(
        "YabanciNufusBuyuklugu",
        {"YabanciNufusBuyuklugu": ("total", "male", "female")},
        province,
        year,
        refresh,
        totals=("total", "male", "female"),
        post=post,
    )
