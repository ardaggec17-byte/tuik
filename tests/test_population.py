import warnings
from typing import Any

import pandas as pd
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


def test_negative_number_rejected(fake_population: Any) -> None:
    fake_population.tables[""] = fake_population.tables[""].replace("86.092.168", "-5", 1)
    with pytest.raises(TuikResponseError, match="invalid number"):
        tuik.population()


def test_unknown_name_in_response(fake_population: Any) -> None:
    fake_population.tables["Hepsi"] = fake_population.tables["Hepsi"].replace(
        "<td>ADANA</td>", "<td>ATLANTIS</td>", 1
    )
    with pytest.raises(TuikResponseError, match="province name"):
        tuik.population(province="all")


AGE_COLUMNS = ["year", "age_group", "age_min", "total", "male", "female"]


def test_age_schema_2024(fake_population: Any) -> None:
    df = tuik.population_by_age(year=2024)
    assert list(df.columns) == AGE_COLUMNS
    groups = df.age_group.tolist()
    assert groups[0] == "0-4" and groups[-1] == "85+" and len(df) == 18
    assert "TOPLAM" not in set(df.age_group)
    assert df.age_min.tolist()[:3] == [0, 5, 10] and df.age_min.iloc[-1] == 85
    assert df.attrs["source_url"].endswith("YasGrubunaGoreNufus")
    assert fake_population.calls == [("YasGrubunaGoreNufus", "0")]


def test_age_dtypes(fake_population: Any) -> None:
    df = tuik.population_by_age()
    assert str(df.age_min.dtype) == "Int64"
    for c in ("year", "total", "male", "female"):
        assert str(df[c].dtype) == "int64"
    assert df.year.is_monotonic_increasing


def test_unknown_kept_1980(fake_population: Any) -> None:
    df = tuik.population_by_age(year=1980)
    last = df.iloc[-1]
    assert last.age_group == "unknown" and last.total == 167440 and pd.isna(last.age_min)
    assert (last.male, last.female) == (86652, 80788)


def test_age_year_missing(fake_population: Any) -> None:
    with pytest.raises(ValueError, match="Available years"):
        tuik.population_by_age(year=1999)


def test_age_total_ok_no_warning(fake_population: Any) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        tuik.population_by_age()


def _age_html(fake_population: Any, old: str, new: str) -> None:
    html = fake_population.tables["age:0"]
    assert old in html
    fake_population.tables["age:0"] = html.replace(old, new, 1)


def test_age_total_mismatch_warns(fake_population: Any) -> None:
    clean = tuik.population_by_age(year=2024)
    html = fake_population.tables["age:0"]
    marker = "<td>TOPLAM</td>"
    i = html.index(marker, html.index("<td>2024</td>"))
    j = html.index("<td>", i + len(marker))
    k = html.index("</td>", j)
    fake_population.tables["age:0"] = html[:j] + "<td>1" + html[k:]
    with pytest.warns(TuikDataWarning):
        df = tuik.population_by_age(year=2024, refresh=True)
    assert df.equals(clean)


def test_age_bad_label(fake_population: Any) -> None:
    _age_html(fake_population, "<td>0-4</td>", "<td>zero</td>")
    with pytest.raises(TuikResponseError, match="age group"):
        tuik.population_by_age()


def test_age_missing_toplam(fake_population: Any) -> None:
    html = fake_population.tables["age:0"]
    fake_population.tables["age:0"] = html.replace("<td>TOPLAM</td>", "<td>85+</td>")
    with pytest.raises(TuikResponseError):
        tuik.population_by_age()


def _dup_first_row(html: str) -> str:
    start = html.index("<tr>", html.index("<tbody>"))
    end = html.index("</tr>", start) + len("</tr>")
    return html[:end] + html[start:end] + html[end:]


def test_country_table_rejects_non_turkiye_level(fake_population: Any) -> None:
    fake_population.tables[""] = fake_population.tables[""].replace(
        "T&#xDC;RK&#x130;YE", "ANKARA", 1
    )
    with pytest.raises(TuikResponseError, match="Düzey"):
        tuik.population()


def test_country_table_rejects_duplicate_year(fake_population: Any) -> None:
    fake_population.tables[""] = _dup_first_row(fake_population.tables[""])
    with pytest.raises(TuikResponseError, match="[Dd]uplicate"):
        tuik.population()


def test_province_table_rejects_duplicate_rows(fake_population: Any) -> None:
    fake_population.tables["Hepsi"] = _dup_first_row(fake_population.tables["Hepsi"])
    with pytest.raises(TuikResponseError, match="[Dd]uplicate"):
        tuik.population(province="all")


def test_age_table_rejects_duplicate_rows(fake_population: Any) -> None:
    fake_population.tables["age:0"] = _dup_first_row(fake_population.tables["age:0"])
    with pytest.raises(TuikResponseError, match="[Dd]uplicate"):
        tuik.population_by_age()


def test_bad_payloads_not_cached(fake_population: Any) -> None:
    from tuik import _cache

    good = tuik.population()
    fake_population.tables[""] = _dup_first_row(fake_population.tables[""])
    with pytest.raises(TuikResponseError):
        tuik.population(refresh=True)
    assert tuik.population().equals(good)
    fake_population.tables["Hepsi"] = _dup_first_row(fake_population.tables["Hepsi"])
    with pytest.raises(TuikResponseError):
        tuik.population(province="all")
    assert _cache.read("population-hepsi") is None
    fake_population.tables["age:0"] = _dup_first_row(fake_population.tables["age:0"])
    with pytest.raises(TuikResponseError):
        tuik.population_by_age()
    assert _cache.read("population-age") is None


def test_population_warning_points_at_caller(fake_population: Any) -> None:
    fake_population.tables[""] = fake_population.tables[""].replace("43.059.434", "43.059.435", 1)
    with pytest.warns(TuikDataWarning) as rec:
        tuik.population()
    assert rec[0].filename == __file__


def test_age_negative_number_rejected(fake_population: Any) -> None:
    import re

    html = fake_population.tables["age:0"]
    new, n = re.subn(r"(<td>0-4</td>\s*<td>)[^<]*(</td>)", r"\g<1>-5\g<2>", html, count=1)
    assert n == 1
    fake_population.tables["age:0"] = new
    with pytest.raises(TuikResponseError, match="invalid number"):
        tuik.population_by_age()
