"""Portal tables published for Türkiye only (HTML tables)."""

import warnings
from typing import Any

import pandas as pd
import pytest
from tests.conftest import _PORTAL, FakePortalClient

import tuik
from tuik.errors import TuikDataWarning, TuikResponseError

FIRST = ["year", "level", "province_code", "province"]


def _strict(name: str, **kwargs: Any) -> pd.DataFrame:
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        return tuik.get(name, **kwargs)


def _edit(fake: FakePortalClient, table: str, level: str, old: str, new: str) -> None:
    html = (_PORTAL / f"{table}-{level}.html").read_text(encoding="utf-8")
    assert html.count(old) >= 1, old
    fake.override[(table, level)] = html.replace(old, new, 1)


def _first_level(df: pd.DataFrame) -> None:
    assert list(df.columns[:4]) == FIRST
    assert set(df["level"]) == {"country"} and set(df["province"]) == {"Türkiye"}
    assert df["province_code"].isna().all() and df.dtypes["province_code"] == "Int64"


@pytest.mark.parametrize(
    "name",
    [
        "foreign_born_population",
        "international_migration_by_country",
        "migration_reasons_by_education",
        "migration_reasons_by_age",
    ],
)
def test_no_province_level(name: str) -> None:
    with pytest.raises(ValueError, match="no province level"):
        tuik.get(name, province="all")


# foreign_born_population ----------------------------------------------------


def test_foreign_born(fake_portal: FakePortalClient) -> None:
    df = _strict("foreign_born_population")
    _first_level(df)
    assert list(df.columns[4:]) == ["country_of_birth", "total", "male", "female"]
    assert df.dtypes["country_of_birth"] == "string" and df.dtypes["total"] == "Int64"
    y = df[df["year"] == 2025]
    assert len(y) == 174
    assert list(y["country_of_birth"].iloc[:2]) == ["Almanya", "Bulgaristan"]
    assert tuple(y.iloc[0][["total", "male", "female"]]) == (341311, 162337, 178974)
    assert fake_portal.calls == [("YurtdisiDogumluNufus", {"value": ""})]
    assert df.attrs["source_url"].endswith("/?value=YurtdisiDogumluNufus")


def test_foreign_born_male_female_warns(fake_portal: FakePortalClient) -> None:
    _edit(fake_portal, "YurtdisiDogumluNufus", "turkiye", "<td>162.337</td>", "<td>162.338</td>")
    with pytest.warns(TuikDataWarning, match="total_equals_male_female"):
        tuik.get("foreign_born_population")


def test_foreign_born_bad_number_raises(fake_portal: FakePortalClient) -> None:
    _edit(fake_portal, "YurtdisiDogumluNufus", "turkiye", "<td>162.337</td>", "<td>abc</td>")
    with pytest.raises(TuikResponseError, match="abc"):
        tuik.get("foreign_born_population")


# international_migration_by_country ----------------------------------------


def test_migration_by_country(fake_portal: FakePortalClient) -> None:
    df = _strict("international_migration_by_country")
    _first_level(df)
    assert list(df.columns[4:]) == ["direction", "country", "total", "male", "female"]
    assert df.dtypes["direction"] == "string" and df.dtypes["country"] == "string"
    y = df[df["year"] == 2024]
    assert list(y["direction"].unique()) == ["in", "out"]
    inn = y[y["direction"] == "in"]
    assert len(inn) == 23 and "Toplam" not in set(inn["country"])
    first = inn.iloc[0]
    assert (first["country"], first["total"]) == ("Türkiye", 103732)
    assert inn[inn["country"] == "Azerbaycan"]["total"].iloc[0] == 20825
    assert int(inn["total"].sum()) == 314588  # TÜİK's TOPLAM row for 2024
    assert [c[0] for c in fake_portal.calls] == [
        "UluslarArasiGelenGoc",
        "UluslarArasiGelenGoc",
        "UluslarArasiGidenGoc",
        "UluslarArasiGidenGoc",
    ]


def test_migration_by_country_total_warns(fake_portal: FakePortalClient) -> None:
    _edit(fake_portal, "UluslarArasiGelenGoc", "hepsi", "<td>20.825</td>", "<td>20.835</td>")
    with pytest.warns(TuikDataWarning) as record:
        tuik.get("international_migration_by_country")
    assert any("international_migration_by_country_total" in str(w.message) for w in record)


# migration_reasons_by_education --------------------------------------------


def test_reasons_by_education(fake_portal: FakePortalClient) -> None:
    df = _strict("migration_reasons_by_education")
    _first_level(df)
    assert list(df.columns[4:]) == ["education", "reason", "count"]
    assert df.dtypes["count"] == "Int64"
    y = df[df["year"] == 2024]
    assert len(y) == 8 * 13
    assert list(y["education"].unique()) == [
        "total",
        "illiterate",
        "literate_no_school",
        "primary_school",
        "lower_secondary",
        "upper_secondary",
        "higher_education",
        "unknown",
    ]
    assert list(y["reason"].iloc[:13]) == [
        "total",
        "job_transfer",
        "new_job",
        "education",
        "family",
        "better_housing",
        "family_dependent",
        "return",
        "health_care",
        "home_purchase",
        "retirement",
        "other",
        "unknown",
    ]
    row = y[(y["education"] == "primary_school") & (y["reason"] == "better_housing")]
    assert row["count"].iloc[0] == 84703


def test_reasons_by_education_row_total_warns(fake_portal: FakePortalClient) -> None:
    _edit(
        fake_portal,
        "EgitimDurumuGocNeden",
        "turkiye",
        "<td>84.703</td>",
        "<td>84.704</td>",
    )
    with pytest.warns(TuikDataWarning, match="migration_reasons_by_education"):
        tuik.get("migration_reasons_by_education")


# migration_reasons_by_age ---------------------------------------------------


def test_reasons_by_age(fake_portal: FakePortalClient) -> None:
    df = _strict("migration_reasons_by_age")
    _first_level(df)
    assert list(df.columns[4:]) == ["age_group", "reason", "total", "male", "female"]
    assert len(df) == 170  # TÜİK omits some empty age × reason cells
    assert list(df["age_group"].unique()[:3]) == ["total", "0-4", "5-9"]
    assert df["age_group"].unique()[-1] == "65+"
    row = df[(df["age_group"] == "0-4") & (df["reason"] == "total")].iloc[0]
    assert (row["total"], row["male"], row["female"]) == (134295, 68737, 65558)
    assert set(df["reason"]) <= {
        "total",
        "job_transfer",
        "new_job",
        "education",
        "family",
        "better_housing",
        "family_dependent",
        "return",
        "health_care",
        "home_purchase",
        "retirement",
        "other",
        "unknown",
    }


def test_reasons_by_age_unknown_reason_raises(fake_portal: FakePortalClient) -> None:
    _edit(
        fake_portal,
        "YasDurumuGocNeden",
        "turkiye",
        "<td>Ev al&#x131;nmas&#x131;</td>",
        "<td>Tatil</td>",
    )
    with pytest.raises(TuikResponseError, match="Tatil"):
        tuik.get("migration_reasons_by_age")
