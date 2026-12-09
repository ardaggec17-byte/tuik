"""Population-portal tables reached through ``tuik.get()`` only (no shortcut function)."""

from __future__ import annotations

from typing import Any

import pandas as pd

from tuik import _nip, _tables, _validate
from tuik._entry import data_function
from tuik._fetch import collects_stale
from tuik._nip import FIRST_COLUMNS as FIRST
from tuik._tables import ProvinceArg, YearArg
from tuik._text import title_tr, tr_fold
from tuik.errors import TuikResponseError
from tuik.migration_stats import _REASON_CODES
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


# Türkiye-only HTML tables -----------------------------------------------------


def _sex_columns(df: pd.DataFrame, raw: pd.DataFrame, what: str) -> None:
    for col, src in zip(_SEX, ("Toplam", "Erkek", "Kadın"), strict=True):
        df[col] = pd.array(_tables.numbers(raw[src], f"{what} {src}"), dtype="Int64")


_FB = "YurtdisiDogumluNufus"


@data_function("annual", "2014 – 2025")
@collects_stale
def foreign_born_population(year: YearArg = None, refresh: bool = False) -> pd.DataFrame:
    """Population born abroad, by country of birth and sex (Türkiye only), largest first."""
    raw, when = _tables.html_table(
        _FB, _FB, "", ["Yıl", "Doğum Yeri", "Toplam", "Erkek", "Kadın"], refresh
    )
    df = _tables.country_frame(raw["Yıl"], _FB)
    df["country_of_birth"] = pd.array(
        [title_tr(x.strip()) for x in raw["Doğum Yeri"]], dtype="string"
    )
    _sex_columns(df, raw, _FB)
    _tables.check_unique_keys(df, ["year", "country_of_birth"], _FB)
    _validate.check_male_female(df)
    df["_o"] = -df["total"]
    return _tables.finish(df, "country", None, year, _FB, when, sort=["_o", "country_of_birth"])


_MIG_PAGE = "UluslararasiGoc"
_MIG = {"in": "UluslarArasiGelenGoc", "out": "UluslarArasiGidenGoc"}
_MIG_HEADER = ["Yıl", "Yabancı Ülke Adı", "Toplam", "Erkek", "Kadın"]


@data_function("annual", "2016 – 2024")
@collects_stale
def international_migration_by_country(year: YearArg = None, refresh: bool = False) -> pd.DataFrame:
    """Immigration (``in``) and emigration (``out``) by country of citizenship.

    ``citizenship`` is ``"Türkiye"`` for Turkish citizens. TÜİK's TOPLAM row is used
    to check the table and then dropped, so the rows of a year add up to the total.
    """
    frames: list[pd.DataFrame] = []
    retrieved = []
    for direction, name in _MIG.items():
        parts: list[pd.DataFrame] = []
        for value in ("", "Hepsi"):
            raw, when = _tables.html_table(name, _MIG_PAGE, value, _MIG_HEADER, refresh)
            retrieved.append(when)
            df = _tables.country_frame(raw["Yıl"], name)
            df["direction"] = pd.array([direction] * len(df), dtype="string")
            df["citizenship"] = pd.array(
                [title_tr(x.strip()) for x in raw["Yabancı Ülke Adı"]], dtype="string"
            )
            _sex_columns(df, raw, name)
            if value == "" and set(df["citizenship"]) != {"Türkiye"}:
                raise TuikResponseError(f"{name}: Türkiye table lists other countries")
            parts.append(df)
        both = pd.concat(parts, ignore_index=True)
        _tables.check_unique_keys(both, ["year", "citizenship"], name)
        _validate.check_male_female(both)
        is_total = both["citizenship"] == "Toplam"
        totals = both[is_total].set_index("year")[_SEX]
        sums = both[~is_total].groupby("year")[_SEX].sum()
        common = totals.index.intersection(sums.index)
        bad = (totals.loc[common] != sums.loc[common]).any(axis=1)
        _validate._report(
            "international_migration_by_country_total",
            [(int(y), "Türkiye") for y in common[bad.to_numpy(bool)]],
        )
        frames.append(both[~is_total])
    out = pd.concat(frames, ignore_index=True)
    out["_d"] = out["direction"].map({"in": 0, "out": 1})
    out["_t"] = out["citizenship"] != "Türkiye"
    out["_o"] = -out["total"]
    return _tables.finish(
        out,
        "country",
        None,
        year,
        _MIG_PAGE,
        min(retrieved),
        sort=["_d", "_t", "_o", "citizenship"],
        names=list(_MIG.values()),
    )


_REASONS_PAGE = "GocEtmeNedenleri"
_EDU_REASONS = "EgitimDurumuGocNeden"
_REASON_ORDER = list(_REASON_CODES.values())
_EDU_LABELS = {
    "Toplam": "total",
    "Okuma Yazma Bilmeyen": "illiterate",
    "Okuma Yazma Bilen Fakat Bir Okul Bitirmeyen": "literate_no_school",
    "İlkokul": "primary_school",
    "İlköğretim, Ortaokul Veya Dengi Meslek Okulu": "lower_secondary",
    "Lise Ve Dengi Meslek Okulu": "upper_secondary",
    "Yükseköğretim": "higher_education",
    "Bilinmeyen": "unknown",
}


@data_function("annual", "2018 – 2024")
@collects_stale
def migration_reasons_by_education(year: YearArg = None, refresh: bool = False) -> pd.DataFrame:
    """Internal migrants by educational attainment and reason (Türkiye only), long format.

    ``reason`` uses the codes of :func:`tuik.migration_reasons`; ``total`` appears both
    as an ``education`` and as a ``reason``.
    """
    header = ["Yıl", "Egitim Durumu", *_REASON_CODES]
    raw, when = _tables.html_table(_EDU_REASONS, _REASONS_PAGE, "", header, refresh)
    wide = _tables.country_frame(raw["Yıl"], _EDU_REASONS)
    wide["_edu"] = _tables.labels(
        [x.strip() for x in raw["Egitim Durumu"]], _EDU_LABELS, _EDU_REASONS
    )
    for label, code in _REASON_CODES.items():
        wide[code] = pd.array(_tables.numbers(raw[label], f"{_EDU_REASONS} {label}"), dtype="Int64")
    _tables.check_unique_keys(wide, ["year", "_edu"], _EDU_REASONS)
    check = "migration_reasons_by_education"
    _validate.check_parts_sum(wide, _REASON_ORDER[1:], "total", f"{check}_reasons_sum")
    _tables.check_categories_sum(wide, "_edu", _REASON_ORDER, f"{check}_education_sum")
    long = wide.melt(
        id_vars=[*FIRST, "_edu"],
        value_vars=_REASON_ORDER,
        var_name="reason",
        value_name="count",
    )
    long["reason"] = long["reason"].astype("string")
    long.insert(len(FIRST), "education", long.pop("_edu").astype("string"))
    long["count"] = long["count"].astype("Int64")
    long["_e"] = _tables.ordered(long["education"], list(_EDU_LABELS.values()))
    long["_r"] = _tables.ordered(long["reason"], _REASON_ORDER)
    return _tables.finish(
        long,
        "country",
        None,
        year,
        _REASONS_PAGE,
        when,
        sort=["_e", "_r"],
        names=[_EDU_REASONS],
    )


_AGE_REASONS = "YasDurumuGocNeden"
_AGE_REASON_LABELS = {
    "Toplam": "total",
    "Tayin/iş değişikliği": "job_transfer",
    "İşe başlamak/iş bulmak": "new_job",
    "Eğitim": "education",
    "Medeni durum değişikliği/ailevi nedenler": "family",
    "Daha iyi konut ve yaşam koşulları": "better_housing",
    "Hane/aile fertlerinden birine bağımlı göç": "family_dependent",
    "Aile yanına/memlekete geri dönme": "return",
    "Sağlık/bakım": "health_care",
    "Ev alınması": "home_purchase",
    "Emeklilik": "retirement",
    "Diğer": "other",
    "Bilinmeyen": "unknown",
}
_AGES = [
    "total",
    *(f"{a}-{a + 4}" for a in range(0, 65, 5)),
    "65+",
]


def _age_group(cell: str) -> str:
    text = "".join(cell.split())
    if tr_fold(text) == "toplam":
        return "total"
    if text not in _AGES:
        raise TuikResponseError(f"{_AGE_REASONS}: unknown age group {cell!r}")
    return text


@data_function("annual", "2018 – 2024")
@collects_stale
def migration_reasons_by_age(year: YearArg = None, refresh: bool = False) -> pd.DataFrame:
    """Internal migrants by age group, reason and sex (Türkiye only).

    ``age_group`` is ``total``, ``0-4`` … ``60-64`` or ``65+``; ``reason`` uses the codes of
    :func:`tuik.migration_reasons`. TÜİK leaves out some empty age × reason cells.
    """
    header = ["Yıl", "Yaş Grubu", "Göç Nedeni", "Toplam", "Erkek", "Kadın"]
    raw, when = _tables.html_table(_AGE_REASONS, _REASONS_PAGE, "", header, refresh)
    df = _tables.country_frame(raw["Yıl"], _AGE_REASONS)
    df["age_group"] = pd.array([_age_group(x) for x in raw["Yaş Grubu"]], dtype="string")
    df["reason"] = pd.array(
        _tables.labels([x.strip() for x in raw["Göç Nedeni"]], _AGE_REASON_LABELS, _AGE_REASONS),
        dtype="string",
    )
    _sex_columns(df, raw, _AGE_REASONS)
    _tables.check_unique_keys(df, ["year", "age_group", "reason"], _AGE_REASONS)
    _validate.check_male_female(df)
    check = "migration_reasons_by_age"
    for outer, inner in (("age_group", "reason"), ("reason", "age_group")):
        for key, part in df.groupby(outer, sort=False):
            sub = part.rename(columns={inner: "_c"})
            _tables.check_categories_sum(
                sub.assign(province=f"{outer}={key}"), "_c", _SEX, f"{check}_{inner}_sum"
            )
    df["_a"] = _tables.ordered(df["age_group"], _AGES)
    df["_r"] = _tables.ordered(df["reason"], _REASON_ORDER)
    return _tables.finish(
        df, "country", None, year, _REASONS_PAGE, when, sort=["_a", "_r"], names=[_AGE_REASONS]
    )
