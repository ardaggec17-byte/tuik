"""Regression tests on real TÜİK SDMX tables.

Each fixture is a slice of a table exactly as TÜİK sent it (series kept whole,
values untouched), cut by ``scripts/build_regression_fixtures.py``. The tests pin
the values a user gets from ``tuik.sdmx_table()``, so a change that alters the
output of these tables, or the warnings they raise, fails here first. Every
pinned value was checked against TÜİK's own data portal.
"""

from __future__ import annotations

import warnings
from pathlib import Path

import pandas as pd
import pytest

import tuik
from tuik import _sdmx

FIX = Path(__file__).parent / "fixtures" / "sdmx_regression"

CASES = {
    "atiksu": "DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1",
    "efgtg": "DF_YAPISAL_EFGTG",
    "bilanco": "DF_BILANCO_HESAPLAR_NACEREV2",
    "uhti": "DF_UHTI_COGRAFI_C",
    "olum_ibbs": "DF_OLUM_BOH_IBBS1_C",
}


class FixtureSdmx:
    """Serves the fixture of one case for both the data and the structure."""

    def __init__(self, case: str) -> None:
        self.case = case

    def fetch_data(
        self,
        dataflow: str,
        key: str = "all",
        version: str = "1.0",
        *,
        progress: bool = False,
        compact: bool = False,
    ) -> str:
        assert dataflow == CASES[self.case]
        return (FIX / f"{self.case}.data.xml").read_text(encoding="utf-8")

    def fetch_constraint(self, dataflow: str, version: str) -> str:
        assert self.case == "atiksu"
        return (FIX.parent / "sdmx_constraint" / "atiksu.xml").read_text(encoding="utf-8")

    def fetch_structure(self, dsd: str, version: str) -> str:
        return (FIX / f"{self.case}.dsd.xml").read_text(encoding="utf-8")


def table(case: str, monkeypatch: pytest.MonkeyPatch) -> tuple[pd.DataFrame, list[str]]:
    """The table as ``tuik.sdmx_table()`` returns it, and the data warnings it raised."""
    monkeypatch.setattr(_sdmx, "_CLIENT", FixtureSdmx(case))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        df = tuik.sdmx_table(CASES[case])
    return df, [str(w.message) for w in caught if issubclass(w.category, tuik.TuikDataWarning)]


def cell(df: pd.DataFrame, period: str, **codes: str) -> float:
    rows = df[df["period"] == period]
    for col, code in codes.items():
        rows = rows[rows[f"{col}_code"] == code]
    assert len(rows) == 1, f"{len(rows)} rows for {period} {codes}"
    return float(rows["value"].iloc[0])


@pytest.mark.parametrize("case", list(CASES))
def test_tidy_shape_and_types(case: str, tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    df, _ = table(case, monkeypatch)
    codes = [c for c in df.columns if c.endswith("_code")]
    assert list(df.columns[:2]) == ["period", "date"]
    assert list(df.columns[-3:]) == ["is_total", "value", "status"]
    assert all(c.removesuffix("_code") in df.columns for c in codes)
    assert pd.api.types.is_datetime64_any_dtype(df["date"]) and df["date"].notna().all()
    assert df["value"].dtype == "float64" and df["is_total"].dtype == "bool"
    assert not df.duplicated([*codes, "period"]).any()


@pytest.mark.parametrize(
    ("case", "rows", "first", "last"),
    [
        ("atiksu", 798, "1994", "2024"),
        ("efgtg", 208, "2009", "2024"),
        ("bilanco", 462, "2009", "2022"),
        ("uhti", 30, "2016", "2025"),
        ("olum_ibbs", 663, "2009", "2025"),
    ],
)
def test_row_counts_and_periods(
    case: str, rows: int, first: str, last: str, tmp_cache: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    df, _ = table(case, monkeypatch)
    assert (len(df), df["period"].min(), df["period"].max()) == (rows, first, last)


def test_wastewater_2002_sea_share_is_flagged(
    tmp_cache: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    df, found = table("atiksu", monkeypatch)
    total = {"aritma_durumu": "_T"}
    assert cell(df, "2002", alici_ortam="1", olcu_birimi="PT", **total) == 74.8
    assert cell(df, "2002", alici_ortam="1", olcu_birimi="BM3", **total) == 885981
    assert cell(df, "2002", alici_ortam="_T", olcu_birimi="BM3", **total) == 2497657
    assert len(found) == 1
    assert "(total differs from the sum of its parts, alici_ortam): 2002 Toplam" in found[0]


def test_retail_value_added_2024_is_flagged(
    tmp_cache: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    df, found = table("efgtg", monkeypatch)
    nace = "iktisadi_faaliyet_nace_rev2"
    assert cell(df, "2024", **{nace: "G47"}) == 591_800_002_277
    assert cell(df, "2024", **{nace: "G"}) == 3_081_532_031_058
    parts = df[(df["period"] == "2024") & df[f"{nace}_code"].str.fullmatch(r"G47\d")]
    assert parts["value"].sum() == 1_095_081_113_073
    assert len(found) == 1
    assert "2024 Toptan ve perakende ticaret" in found[0]
    assert "2024 Perakende ticaret" in found[0]


def test_balance_sheet_contra_accounts_raise_no_warning(
    tmp_cache: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    df, found = table("bilanco", monkeypatch)
    contra = df[df["bilanco_hesap"].str.rstrip().str.endswith("(-)")]
    assert contra["bilanco_hesap_code"].nunique() == 7
    # 2022 trade receivables of mining: 612,609 + 450,558 - 2,341 + 418,328 (1 rounding)
    assert cell(df, "2022", bilanco_hesap="AKTIF_II_A") == 1_479_153
    assert cell(df, "2022", bilanco_hesap="AKTIF_II_A_3") == 2_341
    assert found == []  # adding the "(-)" accounts would flag 2012, 2013 and 2022


def test_service_trade_period_sent_twice_keeps_the_value(
    tmp_cache: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    df, found = table("uhti", monkeypatch)
    assert cell(df, "2024", ekonomik_gosterge="13") == 29.443121
    assert cell(df, "2024", ekonomik_gosterge="14") == 5.179814
    assert df["value"].isna().sum() == 10  # confidential years stay missing
    assert found == []


def test_country_is_the_total_of_its_regions(
    tmp_cache: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    df, found = table("olum_ibbs", monkeypatch)
    # Here the code list itself makes TR the parent of the regions.
    totals = df.groupby("cografi_kapsam_code")["is_total"].first()
    assert totals["TR"] and not totals.drop("TR").any()
    assert len(totals) == 13
    assert round(cell(df, "2009", cografi_kapsam="TR", bebek_cinsiyeti="1"), 6) == 14.646195
    assert found == []  # infant mortality rates are not summed


def _direct(case: str, lang: str) -> tuple[pd.DataFrame, list[str]]:
    """The table built straight from the fixture with ``tidy`` and ``check_totals``."""
    from tuik._sdmx_struct import parse_structure
    from tuik._sdmx_tidy import check_totals, tidy

    struct = parse_structure((FIX / f"{case}.dsd.xml").read_text(encoding="utf-8"), "u")
    series = _sdmx.parse_any((FIX / f"{case}.data.xml").read_text(encoding="utf-8"), "u")
    df = tidy(series, struct, lang=lang)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        check_totals(df, struct, lang=lang)
    return df, [str(w.message) for w in caught if issubclass(w.category, tuik.TuikDataWarning)]


@pytest.mark.parametrize("case", list(CASES))
def test_english_keeps_rows_and_values(case: str) -> None:
    tr, tr_warn = _direct(case, "tr")
    en, en_warn = _direct(case, "en")
    assert en.shape == tr.shape
    tr_codes = [c for c in tr.columns if c.endswith("_code")]
    en_codes = [c for c in en.columns if c.endswith("_code")]
    assert len(tr_codes) == len(en_codes)
    for a, b in zip(tr_codes, en_codes):
        assert en[b].equals(tr[a])
    for col in ("period", "value", "is_total"):
        assert en[col].equals(tr[col])
    assert len(en_warn) == len(tr_warn)


def test_filtered_wastewater_2002_still_flagged(
    tmp_cache: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_sdmx, "_CLIENT", FixtureSdmx("atiksu"))
    with pytest.warns(tuik.TuikDataWarning, match="2002 Toplam"):
        df = tuik.sdmx_table(CASES["atiksu"], filters={"olcu_birimi": "Yüzde"})
    assert cell(df, "2002", alici_ortam="1", aritma_durumu="_T") == 74.8
