"""place_of_birth and citizenship (portal JSON services)."""

import warnings
from typing import Any

import pandas as pd
import pytest
from tests.conftest import FakePortalClient, portal_json

import tuik
from tuik.errors import TuikDataWarning, TuikResponseError

POB = "DogumYeriNufusForTable"
CIT = "TabiyetineYabanciNufusForTable"


def _strict(**kwargs: Any) -> pd.DataFrame:
    name = kwargs.pop("name")
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        return tuik.get(name, **kwargs)


# place_of_birth ------------------------------------------------------------

POB_COLS = [
    "year",
    "level",
    "province_code",
    "province",
    "birth_province_code",
    "birth_place",
    "total",
    "male",
    "female",
]


def test_place_of_birth_country(fake_portal: FakePortalClient) -> None:
    df = _strict(name="place_of_birth")
    assert list(df.columns) == POB_COLS
    for c in ("province_code", "birth_province_code", "total", "male", "female"):
        assert df.dtypes[c] == "Int64"
    assert df.dtypes["birth_place"] == "string"
    assert len(df) == 166 and set(df["province"]) == {"Türkiye"}
    y = df[df["year"] == 2025]
    assert list(y["birth_province_code"].iloc[:2]) == [1, 2]
    assert list(y["birth_place"].iloc[:2]) == ["Adana", "Adıyaman"]
    assert list(y["birth_place"].iloc[-2:]) == ["Yurt dışı", "Bilinmeyen"]
    assert y["birth_province_code"].iloc[-2:].isna().all()
    first = y.iloc[0]
    assert (first["total"], first["male"], first["female"]) == (2236670, 1125155, 1111515)
    assert fake_portal.calls == [(POB, {"ilAdi": "TÜRKİYE", "dogumYeriAd": ""})]
    assert df.attrs["source_url"].endswith("/?value=DogumYerineNufus")


def test_place_of_birth_provinces(fake_portal: FakePortalClient) -> None:
    df = _strict(name="place_of_birth", province="all")
    assert set(df["province_code"]) == {1, 6, 34} and set(df["level"]) == {"province"}
    adana = df[(df["province_code"] == 1) & (df["birth_province_code"] == 1)].iloc[0]
    assert adana["total"] == 1648975
    assert fake_portal.calls == [(POB, {"ilAdi": "", "dogumYeriAd": ""})]


def test_place_of_birth_provinces_checked_against_cached_country(
    fake_portal: FakePortalClient,
) -> None:
    hepsi = portal_json(POB, "hepsi")
    country: dict[int, dict[str, Any]] = {}
    for r in hepsi:
        c = country.setdefault(
            r["DogumYeriKod"],
            {**r, "IlKayitNo": 0, "IlAdi": "TÜRKİYE", "Toplam": 0, "Erkek": 0, "Kadin": 0},
        )
        for k in ("Toplam", "Erkek", "Kadin"):
            c[k] += r[k]
    rows = list(country.values())
    fake_portal.override[(POB, "turkiye")] = rows
    tuik.get("place_of_birth", year=2025)
    _strict(name="place_of_birth", province="all")  # consistent: no warning
    rows[0]["Toplam"] += 7
    rows[0]["Erkek"] += 7
    fake_portal.override[(POB, "turkiye")] = rows
    tuik.get("place_of_birth", refresh=True)
    with pytest.warns(TuikDataWarning, match="place_of_birth_provinces_total"):
        tuik.get("place_of_birth", province="all")


def test_place_of_birth_code_mismatch_raises(fake_portal: FakePortalClient) -> None:
    rows = portal_json(POB, "turkiye")
    rows[0]["DogumYeriKod"] = 5
    fake_portal.override[(POB, "turkiye")] = rows
    with pytest.raises(TuikResponseError, match="ADANA"):
        tuik.get("place_of_birth")


def test_place_of_birth_male_female_warns(fake_portal: FakePortalClient) -> None:
    rows = portal_json(POB, "turkiye")
    rows[0]["Kadin"] += 1
    fake_portal.override[(POB, "turkiye")] = rows
    with pytest.warns(TuikDataWarning, match="total_equals_male_female"):
        tuik.get("place_of_birth")


# citizenship ---------------------------------------------------------------

CIT_COLS = ["year", "level", "province_code", "province", "country_code", "country", "total"]


def test_citizenship_country(fake_portal: FakePortalClient) -> None:
    df = _strict(name="citizenship")
    assert list(df.columns) == CIT_COLS
    for c in ("province_code", "country_code", "total"):
        assert df.dtypes[c] == "Int64"
    assert df.dtypes["country"] == "string"
    assert len(df) == 341
    y = df[df["year"] == 2025]
    assert list(y["country"].iloc[:3]) == ["Türkmenistan", "Irak", "Afganistan"]
    assert list(y["total"].iloc[:3]) == [170411, 147469, 132707]
    assert y["country_code"].iloc[0] == 9835
    assert fake_portal.calls == [(CIT, {"ilAdi": "TÜRKİYE", "yabanciUlkeAdi": ""})]


def test_citizenship_provinces(fake_portal: FakePortalClient) -> None:
    df = _strict(name="citizenship", province="Ankara")
    assert set(df["province"]) == {"Ankara"}
    row = df[df["country"] == "Afganistan"].iloc[0]
    assert row["total"] == 8850


def test_citizenship_yearly_totals_checked(fake_portal: FakePortalClient) -> None:
    hepsi = portal_json(CIT, "hepsi")
    total = sum(r["Toplam"] for r in hepsi)
    one = {**hepsi[0], "IlKayitNo": 0, "IlAdi": "TÜRKİYE", "Toplam": total}
    fake_portal.override[(CIT, "turkiye")] = [one]
    tuik.get("citizenship")
    _strict(name="citizenship", province="all")  # yearly totals agree: no warning
    fake_portal.override[(CIT, "turkiye")] = [{**one, "Toplam": total + 1}]
    tuik.get("citizenship", refresh=True)
    with pytest.warns(TuikDataWarning, match="citizenship_provinces_total"):
        tuik.get("citizenship", province="all")


def test_search_finds_people_tables() -> None:
    assert tuik.search("doğum yeri", as_frame=True)["id"].iloc[0] == "place_of_birth"
    assert tuik.search("uyruk", as_frame=True)["id"].iloc[0] == "citizenship"
