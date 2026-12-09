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


# household_size ---------------------------------------------------------------

_HS = "HanehalkiBuyukluguneGoreHs"
_HS_SIZES = [*(str(i) for i in range(1, 10)), "10+"]
_HS_COLS = [*(f"size_{i}" for i in range(1, 10)), "size_10_plus"]
_HS_HEADER: list[Any] = [
    ("Yıl", "Yıl"),
    ("Düzey", "Düzey"),
    *(("Hanehalkı Büyüklüğüne Göre Hanehalkı Sayısı", s) for s in _HS_SIZES),
]


def _parse_hs(raw: pd.DataFrame) -> pd.DataFrame:
    names = [x.strip() for x in raw[_HS_HEADER[1]]]
    df = _tables.frame(_tables.places(names, None, _HS), _tables.years(raw[_HS_HEADER[0]], _HS))
    for col, head in zip(_HS_COLS, _HS_HEADER[2:], strict=True):
        df[col] = pd.array(_tables.numbers(raw[head], f"{_HS} {head[1]}"), dtype="Int64")
    _tables.check_unique_keys(df, ["year", "province"], _HS)
    return df


@data_function("annual", "2012 – 2025")
@collects_stale
def household_size(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Number of households by household size (1 … 9 persons, 10 or more)."""
    level, codes = _nip.select(province)
    value = "" if level == "country" else "Hepsi"
    raw, when = _tables.html_table(_HS, _HS, value, _HS_HEADER, refresh)
    df = _parse_hs(raw)
    _tables.require_level(df, level, _HS)
    if level == "province":
        country = _tables.fresh_html(_HS, _HS_HEADER)
        if country is not None:
            _tables.check_provinces_match(
                df, _parse_hs(country), [], _HS_COLS, "household_size_provinces_total"
            )
    return _tables.finish(df, level, codes, year, _HS, when)


# 2021 Building and Dwelling Characteristics Survey -----------------------------

_SURVEY_YEAR = 2021
_SURVEY_TOLERANCE = 10  # TÜİK's weighted estimates are rounded independently
_FLOATS = {"Oda Kişi Başı", "Oda Ortalaması", "Kat Ortalaması"}

# table -> (group, TÜİK header -> column); "Toplam" -> the group's total.
_SURVEY: dict[str, tuple[str, dict[str, str]]] = {
    "Mulkiyet": (
        "tenure",
        {
            "Ev Sahibi": "tenure_owner",
            "Kiracı": "tenure_tenant",
            "Diğer": "tenure_other",
            "Bilinmeyen": "tenure_unknown",
        },
    ),
    "OdaSayisi": (
        "rooms",
        {
            "Oda 2 ve Az": "rooms_2_or_fewer",
            "Oda 3": "rooms_3",
            "Oda 4": "rooms_4",
            "Oda 5 ve Fazla": "rooms_5_or_more",
            "Oda Kişi Başı": "rooms_per_person",
            "Oda Ortalaması": "mean_rooms",
        },
    ),
    "Isitma": (
        "heating",
        {
            "Soba": "heating_stove",
            "Kalorifer Kat": "heating_individual",
            "Kalorifer Merkezi": "heating_central",
            "Diğer": "heating_other",
            "Bilinmeyen": "heating_unknown",
        },
    ),
    "YakitTuru": (
        "fuel",
        {
            "Katı Yakıt": "fuel_solid",
            "Doğalgaz": "fuel_natural_gas",
            "Diğer": "fuel_other",
            "Bilinmeyen": "fuel_unknown",
        },
    ),
    "InsaYili": (
        "built",
        {
            "1980 ve Öncesi": "built_1980_or_earlier",
            "1981 ve 2000 Arası": "built_1981_2000",
            "2001 ve Sonrası": "built_2001_or_later",
            "Bilinmeyen": "built_unknown",
        },
    ),
    "KatSayisi": (
        "floors",
        {
            "Kat 1": "floors_1",
            "Kat 2": "floors_2",
            "Kat 3": "floors_3",
            "Kat 4": "floors_4",
            "Kat 5": "floors_5",
            "Kat 6 ve Üstü": "floors_6_or_more",
            "Kat Ortalaması": "mean_floors",
        },
    ),
}
# KatSayisi repeats "Kat Ortalaması" rounded to one decimal; that copy is not kept.
_EXTRA = {"KatSayisi": ["Kat Ortalaması.1"]}


def _survey_header(table: str) -> list[str]:
    return ["İl Adı", "Toplam", *_SURVEY[table][1], *_EXTRA.get(table, [])]


def _survey_frame(table: str, raw: pd.DataFrame) -> pd.DataFrame:
    group, columns = _SURVEY[table]
    names = [x.strip() for x in raw["İl Adı"]]
    df = _tables.frame(_tables.places(names, None, table), [_SURVEY_YEAR] * len(names))
    df[f"_{group}_total"] = pd.array(_tables.numbers(raw["Toplam"], f"{table} Toplam"), "Int64")
    for head, col in columns.items():
        kind = "float" if head in _FLOATS else "int"
        values = _tables.numbers(raw[head], f"{table} {head}", kind)
        df[col] = pd.array(values, dtype="Float64" if kind == "float" else "Int64")
    _tables.check_unique_keys(df, ["province"], table)
    return df


def _counts(table: str) -> list[str]:
    return [c for h, c in _SURVEY[table][1].items() if h not in _FLOATS]


def _survey(
    dataset: str,
    page: str,
    tables: list[str],
    province: ProvinceArg,
    year: YearArg,
    refresh: bool,
) -> pd.DataFrame:
    level, codes = _nip.select(province)
    value = "" if level == "country" else "Hepsi"
    merged: pd.DataFrame | None = None
    retrieved = []
    for table in tables:
        raw, when = _tables.html_table(table, page, value, _survey_header(table), refresh)
        retrieved.append(when)
        df = _survey_frame(table, raw)
        _tables.require_level(df, level, table)
        group = _SURVEY[table][0]
        total = f"_{group}_total"
        _tables.check_parts_close(
            df, _counts(table), total, f"{dataset}_{group}_sum", _SURVEY_TOLERANCE
        )
        if level == "province":
            country = _tables.fresh_html(table, _survey_header(table))
            if country is not None:
                _tables.check_provinces_match(
                    df,
                    _survey_frame(table, country),
                    [],
                    [total, *_counts(table)],
                    f"{dataset}_provinces_total",
                    _SURVEY_TOLERANCE,
                )
        if merged is None:
            merged = df.rename(columns={total: "households"})
            merged.insert(len(FIRST), "households", merged.pop("households"))
        else:
            before = len(merged)
            merged = merged.merge(df, on=FIRST, how="inner")
            if len(merged) != before or len(df) != before:
                raise TuikResponseError(f"{table}: places differ from {tables[0]}")
    assert merged is not None
    return _tables.finish(merged, level, codes, year, page, min(retrieved), names=tables)


@data_function("annual", "2021")
@collects_stale
def dwellings(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Households by tenure, rooms, heating and fuel of their dwelling (2021 survey).

    From TÜİK's "Bina ve Konut Nitelikleri Araştırması, 2021": weighted estimates, so
    TÜİK's own totals differ by a few households between tables; checks allow 10.
    """
    return _survey(
        "dwellings",
        "KonutIstatistikleri",
        ["Mulkiyet", "OdaSayisi", "Isitma", "YakitTuru"],
        province,
        year,
        refresh,
    )


@data_function("annual", "2021")
@collects_stale
def buildings(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Households by construction year and number of floors of their building (2021 survey)."""
    return _survey(
        "buildings", "BinaIstatistikleri", ["InsaYili", "KatSayisi"], province, year, refresh
    )


_FAC = "Kolaylik"
_FAC_HEADER = ["İl Adı", "Kolaylık Türü", "Toplam", "Konut Dışında", "Konut İçinde", "Yok"]
_FAC_LABELS = {"Borulu Su Sistemi": "piped_water", "Tuvalet": "toilet", "Banyo": "bathroom"}
_FAC_COLS = {"Toplam": "total", "Konut İçinde": "inside", "Konut Dışında": "outside", "Yok": "none"}


def _parse_fac(raw: pd.DataFrame) -> pd.DataFrame:
    names = [x.strip() for x in raw["İl Adı"]]
    df = _tables.frame(_tables.places(names, None, _FAC), [_SURVEY_YEAR] * len(names))
    df["facility"] = pd.array(
        _tables.labels([x.strip() for x in raw["Kolaylık Türü"]], _FAC_LABELS, _FAC),
        dtype="string",
    )
    for head, col in _FAC_COLS.items():
        df[col] = pd.array(_tables.numbers(raw[head], f"{_FAC} {head}"), dtype="Int64")
    _tables.check_unique_keys(df, ["province", "facility"], _FAC)
    return df


@data_function("annual", "2021")
@collects_stale
def dwelling_facilities(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Households by piped water, toilet and bathroom inside/outside the dwelling (2021)."""
    level, codes = _nip.select(province)
    value = "" if level == "country" else "Hepsi"
    raw, when = _tables.html_table(_FAC, "KonutIstatistikleri", value, _FAC_HEADER, refresh)
    df = _parse_fac(raw)
    _tables.require_level(df, level, _FAC)
    counts = ["inside", "outside", "none"]
    check = "dwelling_facilities"
    _tables.check_parts_close(df, counts, "total", f"{check}_sum", _SURVEY_TOLERANCE)
    if level == "province":
        country = _tables.fresh_html(_FAC, _FAC_HEADER)
        if country is not None:
            _tables.check_provinces_match(
                df,
                _parse_fac(country),
                ["facility"],
                ["total", *counts],
                f"{check}_provinces_total",
                _SURVEY_TOLERANCE,
            )
    df["_f"] = _tables.ordered(df["facility"], list(_FAC_LABELS.values()))
    return _tables.finish(
        df, level, codes, year, "KonutIstatistikleri", when, sort=["_f"], names=[_FAC]
    )
