import warnings
from typing import Any

import pytest

import tuik
from tuik.errors import TuikDataWarning, TuikResponseError

COLUMNS = ["year", "level", "province_code", "province", "total", "male", "female"]


def test_turkiye(fake_population: Any) -> None:
    df = tuik.population()
    assert list(df.columns) == COLUMNS
    assert set(df.level) == {"country"} and df.province_code.isna().all()
    assert df.year.min() == 1927 and set(df.province) == {"Türkiye"}
    assert str(df.province_code.dtype) == "Int64"
    assert df.attrs["source_url"].endswith("CinsiyeteGoreNufus")
    assert fake_population.calls == [("CinsiyeteGoreNufus", "")]


def test_all_provinces(fake_population: Any) -> None:
    df = tuik.population(province="all")
    assert set(df.level) == {"province"} and (df.year == 2025).sum() == 81
    assert "Türkiye" not in set(df.province)
    assert (df.year == 1927).sum() == 62 and (df.year == 1990).sum() == 73


def test_historical(fake_population: Any) -> None:
    df = tuik.population(province="all", year=1927)
    assert "Bayazıt" in set(df.province)
    assert df[df.province == "Bayazıt"].province_code.isna().all()
    assert "Elazığ" in set(df.province)
    assert 1927 in tuik.population(province="Mersin").year.tolist()


def test_abolished_only_for_all(fake_population: Any) -> None:
    df = tuik.population(province=[6, "adana"], year=1927)
    assert set(df.province) == {"Adana", "Ankara"} and df.province_code.notna().all()


def test_one_province(fake_population: Any) -> None:
    df = tuik.population(province="adana", year=2025)
    assert df.iloc[0][["province_code", "province", "total"]].tolist() == [1, "Adana", 2283609]
    assert len(df) == 1


def test_census_gap(fake_population: Any) -> None:
    with pytest.raises(ValueError, match="Available years"):
        tuik.population(year=1995)


def test_unknown_province(fake_population: Any) -> None:
    with pytest.raises(ValueError):
        tuik.population(province="Atlantis")


def test_cached(fake_population: Any) -> None:
    tuik.population()
    tuik.population()
    assert len(fake_population.calls) == 1
    tuik.population(refresh=True)
    assert len(fake_population.calls) == 2


def test_sum_check_uses_cached_turkiye_only(fake_population: Any) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        tuik.population(province="all")
    assert fake_population.calls == [("CinsiyeteGoreNufus", "Hepsi")]


def test_sum_mismatch_warns(fake_population: Any) -> None:
    fake_population.tables[""] = fake_population.tables[""].replace("86.092.168", "86.092.169", 1)
    with pytest.warns(TuikDataWarning, match="total_equals_male_female"):
        tuik.population()
    with pytest.warns(TuikDataWarning, match="provinces_sum"):
        tuik.population(province="all")


def test_total_male_female_warns(fake_population: Any) -> None:
    fake_population.tables[""] = fake_population.tables[""].replace("43.059.434", "43.059.435", 1)
    with pytest.warns(TuikDataWarning, match="total_equals_male_female"):
        tuik.population()


def test_bad_header(fake_population: Any) -> None:
    fake_population.tables[""] = fake_population.tables[""].replace("Düzey", "Level")
    with pytest.raises(TuikResponseError, match="header"):
        tuik.population()


def test_no_rows(fake_population: Any) -> None:
    html = fake_population.tables[""]
    head, rest = html.split("<tbody>")
    fake_population.tables[""] = head + "<tbody></tbody>" + rest.split("</tbody>")[1]
    with pytest.raises(TuikResponseError):
        tuik.population()


def test_bad_number(fake_population: Any) -> None:
    fake_population.tables[""] = fake_population.tables[""].replace("86.092.168", "abc", 1)
    with pytest.raises(TuikResponseError, match="number"):
        tuik.population()


def test_unknown_name_in_response(fake_population: Any) -> None:
    fake_population.tables["Hepsi"] = fake_population.tables["Hepsi"].replace(
        "<td>ADANA</td>", "<td>ATLANTIS</td>", 1
    )
    with pytest.raises(TuikResponseError, match="province name"):
        tuik.population(province="all")
