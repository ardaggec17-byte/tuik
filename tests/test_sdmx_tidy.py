"""Tests for the tidy SDMX table builder (``tuik._sdmx_tidy.tidy``)."""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd
import pytest

from tuik._sdmx import Obs, parse_any
from tuik._sdmx_struct import Dimension, Structure, parse_structure
from tuik._sdmx_tidy import tidy

FIX = Path(__file__).parent / "fixtures"


def _real() -> pd.DataFrame:
    struct = parse_structure(
        (FIX / "sdmx_struct" / "DSD_TARIM_KUMES_HAY.xml").read_text(encoding="utf-8"), "u"
    )
    series = parse_any((FIX / "sdmx_data" / "annual.xml").read_text(encoding="utf-8"), "u")
    return tidy(series, struct)


def _struct(*dims: Dimension, status: dict[str, str] | None = None) -> Structure:
    return Structure(list(dims), {"OBS_STATUS": status or {"A": "Normal", "P": "Geçici"}}, "X")


def _series(
    rows: list[tuple[dict[str, str], str, float]],
) -> list[tuple[dict[str, str], list[Obs]]]:
    return [(key, [(period, value, {})]) for key, period, value in rows]


def test_columns_and_order() -> None:
    df = _real()
    assert list(df.columns) == [
        "period",
        "date",
        "kumes_hayvan_turu",
        "kumes_hayvan_turu_code",
        "is_total",
        "value",
        "status",
    ]
    assert df["date"].dtype == "datetime64[ns]"
    assert df["value"].dtype == "float64" and df["is_total"].dtype == bool
    assert len(df) == 45
    assert df["kumes_hayvan_turu"].str.len().gt(0).all()
    codes = list(df["kumes_hayvan_turu_code"])
    assert codes == sorted(codes, key=str)  # sorted by code, then date
    first = df[df["kumes_hayvan_turu_code"] == codes[0]]
    assert first["date"].is_monotonic_increasing


def test_constant_dimensions_go_to_attrs() -> None:
    df = _real()
    assert "cografi_kapsam" not in df.columns
    assert df.attrs["constant"]["cografi_kapsam"] == "Türkiye"
    assert "ay_araligi" in df.attrs["constant"]


def test_constant_total_does_not_flag_every_row() -> None:
    df = _real()  # AY_ARALIGI is "_T" on every row
    assert not df["is_total"].any()


def test_quarter_and_other_dates() -> None:
    sex = Dimension("SEX", "Cinsiyet", {"M": "Erkek", "F": "Kadın"})
    rows = [
        ({"SEX": "M"}, "2024-Q2", 1.0),
        ({"SEX": "F"}, "2024-07", 2.0),
        ({"SEX": "M"}, "2023", 3.0),
        ({"SEX": "F"}, "2024-S2", 4.0),
        ({"SEX": "F"}, "2024-W05", 5.0),
    ]
    df = tidy(_series(rows), _struct(sex))
    dates = dict(zip(df["period"], df["date"]))
    assert dates["2024-Q2"] == pd.Timestamp("2024-04-01")
    assert dates["2024-07"] == pd.Timestamp("2024-07-01")
    assert dates["2023"] == pd.Timestamp("2023-01-01")
    assert dates["2024-S2"] == pd.Timestamp("2024-07-01")
    assert pd.isna(dates["2024-W05"])


def test_unknown_code_keeps_code_as_label() -> None:
    sex = Dimension("SEX", "Cinsiyet", {"M": "Erkek"})
    df = tidy(_series([({"SEX": "M"}, "2024", 1.0), ({"SEX": "X9"}, "2024", 2.0)]), _struct(sex))
    assert dict(zip(df["cinsiyet_code"], df["cinsiyet"])) == {"M": "Erkek", "X9": "X9"}


def test_key_dimension_missing_from_structure_is_kept() -> None:
    sex = Dimension("SEX", "Cinsiyet", {"M": "Erkek", "F": "Kadın"})
    rows = [({"SEX": "M", "EXTRA": "a"}, "2024", 1.0), ({"SEX": "F", "EXTRA": "b"}, "2024", 2.0)]
    df = tidy(_series(rows), _struct(sex))
    assert list(df["extra_code"]) == ["b", "a"] or list(df["extra_code"]) == ["a", "b"]
    assert list(df["extra"]) == list(df["extra_code"])


def test_status_label_and_values() -> None:
    sex = Dimension("SEX", "Cinsiyet", {"M": "Erkek", "F": "Kadın"})
    series = [
        ({"SEX": "M"}, [("2024", 1.5, {"OBS_STATUS": "P"})]),
        ({"SEX": "F"}, [("2024", math.nan, {})]),
    ]
    df = tidy(series, _struct(sex))
    by = df.set_index("cinsiyet_code")
    assert by.loc["M", "status"] == "Geçici" and by.loc["F", "status"] == ""
    assert by.loc["M", "value"] == 1.5 and math.isnan(by.loc["F", "value"])


def test_is_total_flags() -> None:
    sex = Dimension("SEX", "Cinsiyet", {"_T": "Toplam", "M": "Erkek", "F": "Kadın"})
    area = Dimension(
        "REF_AREA",
        "Coğrafi Kapsam",
        {"TR": "Türkiye", "TR1": "İstanbul", "TR2": "Batı Marmara"},
    )
    age = Dimension(
        "AGE",
        "Yaş",
        {"Y0-14": "0-14", "Y0-4": "0-4", "Y5-9": "5-9", "Y65+": "65+", "Y65-69": "65-69"},
        {"Y0-4": "Y0-14", "Y5-9": "Y0-14", "Y65-69": "Y65+"},
    )
    rows = [
        ({"SEX": "_T", "REF_AREA": "TR1", "AGE": "Y0-4"}, "2024", 1.0),
        ({"SEX": "M", "REF_AREA": "TR1", "AGE": "Y0-14"}, "2024", 2.0),  # parent, child present
        ({"SEX": "M", "REF_AREA": "TR1", "AGE": "Y0-4"}, "2024", 3.0),  # leaf
        ({"SEX": "M", "REF_AREA": "TR1", "AGE": "Y65+"}, "2024", 4.0),  # parent, no child
        ({"SEX": "F", "REF_AREA": "TR", "AGE": "Y5-9"}, "2024", 5.0),  # TR with TR1 present
        ({"SEX": "F", "REF_AREA": "TR2", "AGE": "Y5-9"}, "2024", 6.0),  # leaf
    ]
    df = tidy(_series(rows), _struct(sex, area, age))
    flags = dict(zip(df["value"], df["is_total"]))
    assert flags == {1.0: True, 2.0: True, 3.0: False, 4.0: False, 5.0: True, 6.0: False}


def test_ref_area_tr_alone_is_not_total() -> None:
    area = Dimension("REF_AREA", "Coğrafi Kapsam", {"TR": "Türkiye", "DE": "Almanya"})
    rows = [({"REF_AREA": "TR"}, "2024", 1.0), ({"REF_AREA": "DE"}, "2024", 2.0)]
    df = tidy(_series(rows), _struct(area))
    assert not df["is_total"].any()


def test_column_name_collisions() -> None:
    a = Dimension("A", "Cinsiyet", {"1": "x", "2": "y"})
    b = Dimension("B", "Cinsiyet", {"1": "x", "2": "y"})
    c = Dimension("C", "Değer", {"1": "x", "2": "y"})
    d = Dimension("D", "Period", {"1": "x", "2": "y"})
    e = Dimension("E", "Status (durum)", {"1": "x", "2": "y"})
    rows = [
        ({"A": "1", "B": "1", "C": "1", "D": "1", "E": "1"}, "2024", 1.0),
        ({"A": "2", "B": "2", "C": "2", "D": "2", "E": "2"}, "2024", 2.0),
    ]
    df = tidy(_series(rows), _struct(a, b, c, d, e))
    assert list(df.columns) == [
        "period",
        "date",
        "cinsiyet",
        "cinsiyet_code",
        "cinsiyet_2",
        "cinsiyet_2_code",
        "deger",
        "deger_code",
        "period_2",
        "period_2_code",
        "status_durum",
        "status_durum_code",
        "is_total",
        "value",
        "status",
    ]


def _real_en() -> pd.DataFrame:
    struct = parse_structure(
        (FIX / "sdmx_struct" / "DSD_TARIM_KUMES_HAY.xml").read_text(encoding="utf-8"), "u"
    )
    series = parse_any((FIX / "sdmx_data" / "annual.xml").read_text(encoding="utf-8"), "u")
    return tidy(series, struct, lang="en")


def test_tidy_english_labels_and_columns() -> None:
    tr, en = _real(), _real_en()
    assert list(en.columns) == [
        "period",
        "date",
        "poultry_type",
        "poultry_type_code",
        "is_total",
        "value",
        "status",
    ]
    for col in ("period", "date", "is_total", "value"):
        assert en[col].equals(tr[col])
    assert en["poultry_type_code"].equals(tr["kumes_hayvan_turu_code"])
    turkey = en[en["poultry_type_code"] == "1_6"]["poultry_type"]
    assert set(turkey) == {"Turkey"}
    assert en.attrs["constant"]["reference_area"] == "Türkiye"


def test_tidy_english_status_labels() -> None:
    sex = Dimension("SEX", "Cinsiyet", {"M": "Erkek"}, name_en="Sex", labels_en={"M": "Male"})
    struct = Structure(
        [sex, Dimension("AGE", "Yaş", {"1": "Bir", "2": "İki"})],
        {"OBS_STATUS": {"P": "Geçici"}},
        "X",
        {"OBS_STATUS": {"P": "Provisional"}},
    )
    series = [
        ({"SEX": "M", "AGE": "1"}, [("2024", 1.0, {"OBS_STATUS": "P"})]),
        ({"SEX": "M", "AGE": "2"}, [("2024", 2.0, {})]),
    ]
    df = tidy(series, struct, lang="en")
    assert list(df["status"]) == ["Provisional", ""]
    assert list(df["yas"]) == ["Bir", "İki"]  # no English: Turkish label and name
    assert df.attrs["constant"] == {"sex": "Male"}


def test_name_ending_in_code_is_not_a_code_column() -> None:
    # TÜİK's English name of FAALIYET_KOD is "Activity Code": its label column must
    # not end in "_code", which marks code columns.
    act = Dimension(
        "FAALIYET_KOD", "Faaliyet Kodu", {"A": "Tarım", "B": "Madencilik"}, name_en="Activity Code"
    )
    area = Dimension("REF_AREA", "Coğrafi Kapsam", {"TR1": "İstanbul", "TR2": "Batı Marmara"})
    struct = _struct(act, area)
    series = _series(
        [
            ({"FAALIYET_KOD": "B", "REF_AREA": "TR1"}, "2024", 1.0),
            ({"FAALIYET_KOD": "A", "REF_AREA": "TR2"}, "2024", 2.0),
            ({"FAALIYET_KOD": "A", "REF_AREA": "TR1"}, "2024", 3.0),
        ]
    )
    en = tidy(series, struct, lang="en")
    tr = tidy(series, struct)
    assert [c for c in en.columns if c.startswith("activity")] == ["activity", "activity_code"]
    assert en["value"].equals(tr["value"])  # same row order in both languages


@pytest.mark.parametrize("attribute", ["CONF_STATUS", "CONF", "GIZLILIK", "GIZLILIK_DURUMU"])
def test_confidential_empty_values_say_so(attribute: str) -> None:
    nan = math.nan
    struct = Structure(
        [Dimension("FREQ", "Sıklık", {"A": "Yıllık"})],
        {
            "OBS_STATUS": {"A": "Normal değer", "P": "Geçici", "_Z": "Uygulanabilir değil"},
            attribute: {"C": "Gizli veri", "F": "Yayıma serbest"},
        },
        "X",
        {attribute: {"C": "Confidential"}},
    )
    obs: list[Obs] = [
        ("2017", nan, {attribute: "C"}),
        ("2018", nan, {attribute: "C", "OBS_STATUS": "A"}),
        ("2019", nan, {attribute: "C", "OBS_STATUS": "P"}),
        ("2020", nan, {attribute: "C", "OBS_STATUS": "_Z"}),  # TÜİK's own reason stays
        ("2021", nan, {attribute: "F", "OBS_STATUS": "A"}),
        ("2022", 5.0, {attribute: "C", "OBS_STATUS": "A"}),  # published after all
        ("2023", 6.0, {attribute: "F"}),
    ]
    series: list[tuple[dict[str, str], list[Obs]]] = [({"FREQ": "A"}, obs)]
    assert list(tidy(series, struct)["status"]) == [
        "Gizli veri",
        "Gizli veri",
        "Gizli veri",
        "Uygulanabilir değil",
        "Normal değer",
        "Normal değer",
        "",
    ]
    assert tidy(series, struct, "en")["status"][0] == "Confidential"
