"""Population-portal tables reached through ``tuik.get()`` only (no shortcut function)."""

from __future__ import annotations

from typing import Any

import pandas as pd

from tuik import _nip, _tables, _validate
from tuik._entry import data_function
from tuik._fetch import collects_stale
from tuik._tables import ProvinceArg, YearArg
from tuik._text import title_tr, tr_fold
from tuik.errors import TuikResponseError
from tuik.provinces import canonical_from_tuik

_SEX = ["total", "male", "female"]
_SEX_SRC = ("Toplam", "Erkek", "Kadin")


# place_of_birth -------------------------------------------------------------

_POB_PAGE = "DogumYerineNufus"
_POB = "DogumYeriNufusForTable"
_POB_SPECIAL = {98: ("yurtdisi", "Yurt dışı"), 99: ("bilinmeyen", "Bilinmeyen")}


def _birth_place(code: int, raw: str) -> tuple[int | None, str]:
    if code in _POB_SPECIAL:
        key, display = _POB_SPECIAL[code]
        if tr_fold(raw) != key:
            raise TuikResponseError(f"{_POB}: birth place code {code} is {raw!r}")
        return None, display
    canon, display = canonical_from_tuik(raw)
    if canon != code:
        raise TuikResponseError(f"{_POB}: birth place code {code} does not match {raw!r}")
    return canon, display


def _parse_pob(rows: list[dict[str, Any]]) -> pd.DataFrame:
    f = _tables.fields(
        rows,
        _POB,
        ints=("Yil", "IlKayitNo", "DogumYeriKod", *_SEX_SRC),
        strings=("IlAdi", "DogumYeriAd"),
    )
    df = _tables.frame(_tables.places(f["IlAdi"], f["IlKayitNo"], _POB), f["Yil"])
    cache: dict[tuple[int, str], tuple[int | None, str]] = {}
    births: list[tuple[int | None, str]] = []
    for code, raw in zip(f["DogumYeriKod"], f["DogumYeriAd"], strict=True):
        if (code, raw) not in cache:
            cache[(code, raw)] = _birth_place(code, raw)
        births.append(cache[(code, raw)])
    df["birth_province_code"] = pd.array([b[0] for b in births], dtype="Int64")
    df["birth_place"] = pd.array([b[1] for b in births], dtype="string")
    for col, src in zip(_SEX, _SEX_SRC, strict=True):
        df[col] = pd.array(f[src], dtype="Int64")
    df["_o"] = f["DogumYeriKod"]
    _tables.check_unique_keys(df, ["year", "province", "_o"], _POB)
    return df


@data_function("annual", "2014 – 2025")
@collects_stale
def place_of_birth(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Population by province of residence and province of birth, by sex (ADNKS).

    ``birth_place`` is a province, ``"Yurt dışı"`` (born abroad) or ``"Bilinmeyen"``;
    ``birth_province_code`` is empty for the last two.
    """
    level, codes = _nip.select(province)
    rows, when = _tables.json_rows(_POB, _POB_PAGE, level, refresh, {"dogumYeriAd": ""})
    df = _parse_pob(rows)
    _validate.check_male_female(df)
    if level == "province":
        country = _tables.fresh_json(_POB, "country")
        if country is not None:
            _tables.check_provinces_match(
                df, _parse_pob(country), ["_o"], _SEX, "place_of_birth_provinces_total"
            )
    return _tables.finish(df, level, codes, year, _POB_PAGE, when, sort=["_o"])


# citizenship ----------------------------------------------------------------

_CIT_PAGE = "TabiiyetYabanciNufus"
_CIT = "TabiyetineYabanciNufusForTable"


def _parse_cit(rows: list[dict[str, Any]]) -> pd.DataFrame:
    f = _tables.fields(
        rows,
        _CIT,
        ints=("Yil", "IlKayitNo", "YabanciUlkeKodu", "Toplam"),
        strings=("IlAdi", "YabanciUlkeAd"),
    )
    df = _tables.frame(_tables.places(f["IlAdi"], f["IlKayitNo"], _CIT), f["Yil"])
    df["country_code"] = pd.array(f["YabanciUlkeKodu"], dtype="Int64")
    df["country"] = pd.array([title_tr(c) for c in f["YabanciUlkeAd"]], dtype="string")
    df["total"] = pd.array(f["Toplam"], dtype="Int64")
    _tables.check_unique_keys(df, ["year", "province", "country_code"], _CIT)
    return df


@data_function("annual", "2012 – 2025")
@collects_stale
def citizenship(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Foreign population by country of citizenship (ADNKS), largest first.

    TÜİK's province tables do not add up to the Türkiye table, so only "provinces
    above Türkiye" is checked.
    """
    level, codes = _nip.select(province)
    rows, when = _tables.json_rows(_CIT, _CIT_PAGE, level, refresh, {"yabanciUlkeAdi": ""})
    df = _parse_cit(rows)
    _validate.check_non_negative_int(df, "total")
    if level == "province":
        country = _tables.fresh_json(_CIT, "country")
        if country is not None:
            sums = df.groupby(["year", "country_code"])["total"].sum()
            tr = _parse_cit(country).set_index(["year", "country_code"])["total"]
            both = pd.concat([sums.rename("p"), tr.rename("t")], axis=1, join="inner")
            years = sorted({int(y) for y, _ in both.index[(both["p"] > both["t"]).to_numpy(bool)]})
            _validate._report(
                "citizenship_provinces_above_country", [(y, "Türkiye") for y in years]
            )
    df["_o"] = -df["total"]
    return _tables.finish(df, level, codes, year, _CIT_PAGE, when, sort=["_o", "country"])
