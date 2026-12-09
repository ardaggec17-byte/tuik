"""Vital statistics: births, deaths, marriages and divorces."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping

import pandas as pd

from tuik import _nip, _validate
from tuik._entry import data_function
from tuik._fetch import collects_stale
from tuik._http import BASE

__all__ = ["births", "deaths", "divorces", "marriages"]

ProvinceArg = None | str | int | Iterable[str | int]
YearArg = None | int | Iterable[int]


def topic_table(
    page: str,
    columns: Mapping[str, tuple[str, ...]],
    province: ProvinceArg,
    year: YearArg,
    refresh: bool,
    totals: Iterable[str] = (),
    post: Callable[[pd.DataFrame], pd.DataFrame] | None = None,
) -> pd.DataFrame:
    """Build one topic table from several "Yıl | Düzey" datasets.

    ``columns`` maps each source dataset name (in output order) to the English names
    of its value columns, matched positionally to the dataset's TÜİK headers in
    ``_nip.DATASETS``. Each dataset is loaded at the level implied by ``province``,
    renamed, outer-merged, and finalized (``province``/``year`` filters, sorting,
    attrs). At province level, every English column named in ``totals`` is checked
    against the Türkiye value (a ``TuikDataWarning`` on mismatch), per source table
    before merging and only if that dataset's country table is already cached and fresh.
    ``post``, if given, receives the merged frame (before ``finalize``) and returns
    the frame to finalize; use it for checks across datasets and to drop columns.
    ``page`` is the portal page used for ``attrs["source_url"]``.
    """
    level, codes = _nip.select(province)
    checked = set(totals)
    frames: list[pd.DataFrame] = []
    retrieved = []
    for name, english in columns.items():
        headers = _nip.DATASETS[name].header["province"][2:]
        if len(headers) != len(english):
            raise ValueError(f"{name}: {len(headers)} source columns, {len(english)} names")
        df, when = _nip.load(name, level, refresh)
        df = df.rename(columns=dict(zip(headers, english)))
        if level == "province":
            country = _nip.fresh_country(name)
            if country is not None:
                country = country.rename(columns=dict(zip(headers, english)))
                for col in english:
                    if col in checked:
                        _validate.check_provinces_total(df, country, col, f"{col}_provinces_total")
        frames.append(df)
        retrieved.append(when)
    merged = _nip.merge(frames)
    if post is not None:
        merged = post(merged)
    return _nip.finalize(merged, codes, year, f"{BASE}/?value={page}", list(columns), retrieved)


@data_function("annual", "2009 – 2025")
@collects_stale
def births(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Live births, crude birth rate (per mille) and total fertility rate."""
    return topic_table(
        "Dogum",
        {
            "CanliDogum": ("births",),
            "KabaDogumHizi": ("crude_birth_rate",),
            "ToplamDoHizi": ("total_fertility_rate",),
        },
        province,
        year,
        refresh,
        totals=("births",),
    )


@data_function("annual", "2009 – 2025")
@collects_stale
def deaths(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Deaths, infant deaths and under-five deaths, with their rates (per mille)."""
    return topic_table(
        "Olum",
        {
            "Olum": ("deaths",),
            "KabaOlumHizi": ("crude_death_rate",),
            "BebekOlumu": ("infant_deaths",),
            "BebekOlumHizi": ("infant_mortality_rate",),
            "BesYasAltiOlum": ("under5_deaths",),
            "BesYasAltiOlumHizi": ("under5_mortality_rate",),
        },
        province,
        year,
        refresh,
        totals=("deaths", "infant_deaths", "under5_deaths"),
    )


@data_function("annual", "2010 – 2025")
@collects_stale
def marriages(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Marriages, crude marriage rate (per mille) and mean age at first marriage."""
    return topic_table(
        "Evlenme",
        {
            "Evlenme": ("marriages",),
            "KabaEvlenmeHizi": ("crude_marriage_rate",),
            "OrtaIlkEvlenYasi": ("mean_age_first_marriage_male", "mean_age_first_marriage_female"),
        },
        province,
        year,
        refresh,
        totals=("marriages",),
    )


@data_function("annual", "2001 – 2025")
@collects_stale
def divorces(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Divorces and crude divorce rate (per mille)."""
    return topic_table(
        "Bosanma",
        {"Bosanma": ("divorces",), "KabaBosanmaHizi": ("crude_divorce_rate",)},
        province,
        year,
        refresh,
        totals=("divorces",),
    )
