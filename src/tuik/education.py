"""Educational attainment of the population aged 6 and over (ADNKS)."""

from __future__ import annotations

import pandas as pd

from tuik import _nip, _tables, _validate
from tuik._entry import data_function
from tuik._fetch import collects_stale
from tuik._tables import ProvinceArg, YearArg

__all__ = ["education"]

_PAGE = "EgitimDurumu"
_ENDPOINT = "EgitimDurumForTable"

# TÜİK label -> code, in the order rows are returned.
EDUCATION_LEVELS: dict[str, str] = {
    "TOPLAM": "total",
    "OKUMA YAZMA BİLMEYEN": "illiterate",
    "OKUMA YAZMA BİLEN FAKAT BİR OKUL BİTİRMEYEN": "literate_no_school",
    "İLKOKUL": "primary_school",
    "İLKÖĞRETİM": "primary_education",
    "ORTAOKUL VEYA DENGİ MESLEK OKULU": "lower_secondary",
    "LİSE VEYA DENGİ MESLEK OKULU": "upper_secondary",
    "YÜKSEKOKUL VEYA FAKÜLTE": "higher_education",
    "YÜKSEK LİSANS VE ÜZERİ": "masters_or_higher",
    "BİLİNMEYEN": "unknown",
}
_ORDER = list(EDUCATION_LEVELS.values())
_COUNTS = ["total", "male", "female"]


def _parse(rows: list[dict[str, object]]) -> pd.DataFrame:
    f = _tables.fields(
        rows,
        _ENDPOINT,
        ints=("Yil", "IlKodu", "Toplam", "Erkek", "Kadin"),
        floats=("ErkekOran", "KadinOran"),
        strings=("IlAdi", "EgitimDurum"),
    )
    df = _tables.frame(_tables.places(f["IlAdi"], f["IlKodu"], _ENDPOINT), f["Yil"])
    df["education"] = pd.array(
        _tables.labels(f["EgitimDurum"], EDUCATION_LEVELS, _ENDPOINT), dtype="string"
    )
    for col, src in zip(_COUNTS, ("Toplam", "Erkek", "Kadin"), strict=True):
        df[col] = pd.array(f[src], dtype="Int64")
    is_total = (df["education"] == "total").to_numpy(bool)
    for col, src in (("male_pct", "ErkekOran"), ("female_pct", "KadinOran")):
        values = pd.array(f[src], dtype="Float64")
        values[is_total] = pd.NA  # TÜİK prints 0.0 for the total row
        df[col] = values
    _tables.check_unique_keys(df, ["year", "province", "education"], _ENDPOINT)
    return df


@data_function("annual", "2008 – 2025")
@collects_stale
def education(
    province: ProvinceArg = None, year: YearArg = None, refresh: bool = False
) -> pd.DataFrame:
    """Population aged 6+ by educational attainment and sex (ADNKS).

    ``education`` is one of ``total, illiterate, literate_no_school, primary_school,
    primary_education, lower_secondary, upper_secondary, higher_education,
    masters_or_higher, unknown``; ``male_pct``/``female_pct`` are TÜİK's shares (%)
    of the category among all males/females (empty for ``total``).
    """
    level, codes = _nip.select(province)
    rows, when = _tables.json_rows(_ENDPOINT, _PAGE, level, refresh)
    df = _parse(rows)
    _validate.check_male_female(df)
    _tables.check_categories_sum(df, "education", _COUNTS, "education_categories_sum")
    for col in ("male_pct", "female_pct"):
        _validate.check_rate_range(df, col)
    if level == "province":
        _tables.check_provinces_match(
            df[df["level"] == "province"],
            df[df["level"] == "country"],
            ["education"],
            _COUNTS,
            "education_provinces_total",
        )
    df["_o"] = _tables.ordered(df["education"], _ORDER)
    return _tables.finish(df, level, codes, year, _PAGE, when, sort=["_o"])
