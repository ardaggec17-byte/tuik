import warnings

import pandas as pd
import pytest
from tests.conftest import FakePortalClient, portal_json

import tuik
from tuik.errors import TuikDataWarning, TuikResponseError

COLS = [
    "year",
    "level",
    "province_code",
    "province",
    "education",
    "total",
    "male",
    "female",
    "male_pct",
    "female_pct",
]
ORDER = [
    "total",
    "illiterate",
    "literate_no_school",
    "primary_school",
    "primary_education",
    "lower_secondary",
    "upper_secondary",
    "higher_education",
    "masters_or_higher",
    "unknown",
]
EP = "EgitimDurumForTable"


def _quiet() -> pd.DataFrame:
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        return tuik.education()


def test_country_schema_and_values(fake_portal: FakePortalClient) -> None:
    df = _quiet()
    assert list(df.columns) == COLS
    assert df.dtypes["year"] == "int64"
    for c in ("province_code", "total", "male", "female"):
        assert df.dtypes[c] == "Int64"
    assert df.dtypes["male_pct"] == "Float64" and df.dtypes["female_pct"] == "Float64"
    assert df.dtypes["education"] == "string"
    assert len(df) == 20
    assert set(df["level"]) == {"country"} and set(df["province"]) == {"Türkiye"}
    assert df["province_code"].isna().all()
    row = df[(df["year"] == 2025) & (df["education"] == "illiterate")].iloc[0]
    assert (row["total"], row["male"], row["female"]) == (1707681, 295576, 1412105)
    assert (row["male_pct"], row["female_pct"]) == (0.7, 3.6)
    assert fake_portal.calls == [(EP, {"ilAdi": "TÜRKİYE"})]
    assert df.attrs["source_url"].endswith("/?value=EgitimDurumu")


def test_categories_in_fixed_order(fake_portal: FakePortalClient) -> None:
    df = _quiet()
    assert list(df[df["year"] == 2025]["education"]) == ORDER
    assert list(df["year"].unique()) == [2024, 2025]


def test_total_row_has_no_percentages(fake_portal: FakePortalClient) -> None:
    df = _quiet()
    total = df[df["education"] == "total"]
    assert total["male_pct"].isna().all() and total["female_pct"].isna().all()


def test_all_provinces(fake_portal: FakePortalClient) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        df = tuik.education(province="all")
    assert len(df) == 81 * 10 * 2
    assert set(df["level"]) == {"province"}
    assert "Türkiye" not in set(df["province"])
    adana = df[(df["year"] == 2025) & (df["province_code"] == 1)]
    assert adana["province"].iloc[0] == "Adana"
    row = adana[adana["education"] == "illiterate"].iloc[0]
    assert (row["total"], row["male"], row["female"]) == (53649, 9430, 44219)
    assert fake_portal.calls == [(EP, {"ilAdi": ""})]


def test_one_province_and_year(fake_portal: FakePortalClient) -> None:
    df = tuik.education(province="Adana", year=2025)
    assert len(df) == 10 and set(df["province"]) == {"Adana"}


def test_get_and_range(fake_portal: FakePortalClient) -> None:
    df = tuik.get("education", start=2025, end=2025)
    assert set(df["year"]) == {2025} and len(df) == 10


def test_unknown_label_raises(fake_portal: FakePortalClient) -> None:
    rows = portal_json(EP, "turkiye")
    rows[0]["EgitimDurum"] = "DOKTORA"
    fake_portal.override[(EP, "turkiye")] = rows
    with pytest.raises(TuikResponseError, match="DOKTORA"):
        tuik.education()


def test_missing_field_raises(fake_portal: FakePortalClient) -> None:
    rows = portal_json(EP, "turkiye")
    del rows[3]["Erkek"]
    fake_portal.override[(EP, "turkiye")] = rows
    with pytest.raises(TuikResponseError, match="Erkek"):
        tuik.education()


def test_male_female_check_warns(fake_portal: FakePortalClient) -> None:
    rows = portal_json(EP, "turkiye")
    rows[1]["Erkek"] += 5
    fake_portal.override[(EP, "turkiye")] = rows
    with pytest.warns(TuikDataWarning) as record:
        tuik.education()
    assert any("total_equals_male_female" in str(w.message) for w in record)


def test_categories_sum_check_warns(fake_portal: FakePortalClient) -> None:
    rows = portal_json(EP, "turkiye")
    i = next(i for i, r in enumerate(rows) if r["EgitimDurum"] == "İLKOKUL")
    rows[i]["Toplam"] += 10
    rows[i]["Erkek"] += 10
    fake_portal.override[(EP, "turkiye")] = rows
    with pytest.warns(TuikDataWarning, match="education_categories"):
        tuik.education()


def test_provinces_total_check_warns(fake_portal: FakePortalClient) -> None:
    rows = portal_json(EP, "hepsi")
    for r in rows:
        if r["IlKodu"] == 6 and r["Yil"] == 2025 and r["EgitimDurum"] in ("TOPLAM", "İLKOKUL"):
            r["Toplam"] += 100
            r["Kadin"] += 100
    fake_portal.override[(EP, "hepsi")] = rows
    with pytest.warns(TuikDataWarning, match="education_provinces"):
        tuik.education(province="all")


def test_search_finds_education() -> None:
    hits = tuik.search("eğitim durumu", as_frame=True)
    assert hits["id"].iloc[0] == "education"
    assert tuik.search("okuma yazma", as_frame=True)["id"].iloc[0] == "education"
