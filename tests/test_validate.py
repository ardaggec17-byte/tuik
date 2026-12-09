import warnings

import pandas as pd
import pytest

from tuik._validate import (
    KNOWN_EXCEPTIONS,
    check_age_total,
    check_difference,
    check_male_female,
    check_migration_symmetry,
    check_parts_sum,
    check_provinces_sum,
    check_provinces_total,
)
from tuik.errors import TuikDataWarning


def _silent(fn, *args):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return fn(*args)


def test_known_exceptions_constant():
    assert ("total_equals_male_female", 1960, "Amasya") in KNOWN_EXCEPTIONS


def test_known_exception_silent():
    df = pd.DataFrame(
        {
            "year": [1960],
            "province": ["Amasya"],
            "total": [257281],
            "male": [124227],
            "female": [113516],
        }
    )
    assert _silent(check_male_female, df) == []


def test_male_female_ok_silent():
    df = pd.DataFrame(
        {"year": [2024], "province": ["Ankara"], "total": [9], "male": [4], "female": [5]}
    )
    assert _silent(check_male_female, df) == []


def test_new_inconsistency_warns():
    df = pd.DataFrame(
        {"year": [2024], "province": ["Ankara"], "total": [10], "male": [4], "female": [5]}
    )
    with pytest.warns(TuikDataWarning, match="total_equals_male_female.*2024.*Ankara"):
        assert check_male_female(df) == [(2024, "Ankara")]


def test_warning_caps_at_five():
    n = 8
    df = pd.DataFrame(
        {
            "year": [2000 + i for i in range(n)],
            "province": ["X"] * n,
            "total": [10] * n,
            "male": [1] * n,
            "female": [1] * n,
        }
    )
    with pytest.warns(TuikDataWarning, match="and 3 more"):
        assert len(check_male_female(df)) == n


def _mig(year, alan, veren, aldigi, verdigi):
    return {
        "Yil": year,
        "AlanIlKodu": alan,
        "VerenIlKodu": veren,
        "AldigiGoc": aldigi,
        "VerdigiGoc": verdigi,
        "AlanIlAdi": f"P{alan}",
        "VerenIlAdi": f"P{veren}",
    }


def test_migration_symmetry():
    rows = [_mig(2020, 1, 2, 5, 7), _mig(2020, 2, 1, 7, 5)]
    assert _silent(check_migration_symmetry, rows) == []
    rows[1]["AldigiGoc"] = "8"
    with pytest.warns(TuikDataWarning, match="migration_symmetry"):
        res = check_migration_symmetry(rows)
    assert len(res) == 1 and res[0][0] == 2020


def test_migration_missing_reverse():
    with pytest.warns(TuikDataWarning):
        assert len(check_migration_symmetry([_mig(2020, 1, 2, 5, 7)])) == 1


def test_provinces_sum():
    prov = pd.DataFrame({"year": [2020, 2020], "province": ["A", "B"], "total": [3, 4]})
    country = pd.DataFrame({"year": [2020], "total": [7]})
    assert _silent(check_provinces_sum, prov, country) == []
    country["total"] = 8
    with pytest.warns(TuikDataWarning, match="provinces_sum.*2020.*Türkiye"):
        assert check_provinces_sum(prov, country) == [(2020, "Türkiye")]


def test_age_total():
    groups = pd.DataFrame({"year": [2020, 2020], "total": [3, 4], "male": [1, 2], "female": [2, 2]})
    assert _silent(check_age_total, groups, {2020: (7, 3, 4)}) == []
    with pytest.warns(TuikDataWarning, match="age_total"):
        assert check_age_total(groups, {2020: (7, 3, 5)}) == [(2020, "Türkiye")]


def test_migration_label_independent_of_row_order():
    rows = [_mig(2020, 1, 2, 5, 7), _mig(2020, 2, 1, 9, 9)]
    with pytest.warns(TuikDataWarning):
        fwd = check_migration_symmetry(rows)
    with pytest.warns(TuikDataWarning):
        rev = check_migration_symmetry(rows[::-1])
    assert fwd == rev
    assert len(fwd) == 1
    assert fwd[0][1] == "P1→P2"  # row with veren code 1 < alan code 2


def test_known_exception_and_new_violation_together():
    df = pd.DataFrame(
        {
            "year": [1960, 2024],
            "province": ["Amasya", "Ankara"],
            "total": [257281, 10],
            "male": [124227, 4],
            "female": [113516, 5],
        }
    )
    with pytest.warns(TuikDataWarning) as rec:
        assert check_male_female(df) == [(2024, "Ankara")]
    assert "Amasya" not in str(rec[0].message)


def test_migration_label_uses_names_mapping():
    rows = [_mig(2020, 1, 2, 5, 7), _mig(2020, 2, 1, 9, 9)]
    with pytest.warns(TuikDataWarning, match="2020 Adana→Adıyaman"):
        res = check_migration_symmetry(rows, {1: "Adana", 2: "Adıyaman"})
    assert res == [(2020, "Adana→Adıyaman")]


def _frame(**cols):
    n = len(next(iter(cols.values())))
    data = {"year": [2020] * n, "province": [f"P{i}" for i in range(n)]}
    data.update({k: pd.array(v, dtype="Int64") for k, v in cols.items()})
    return pd.DataFrame(data)


def test_parts_sum_clean_silent():
    df = _frame(a=[1, 2], b=[3, 4], t=[4, 6])
    assert _silent(check_parts_sum, df, ["a", "b"], "t", "x") == []


def test_parts_sum_violation_warns():
    df = _frame(a=[1, 2], b=[3, 4], t=[4, 7])
    with pytest.warns(TuikDataWarning, match=r"\(x\).*2020 P1"):
        assert check_parts_sum(df, ["a", "b"], "t", "x") == [(2020, "P1")]


def test_parts_sum_skips_na():
    # row 1 would be flagged (0 + 4 != 3) if NA were treated as 0
    df = _frame(a=[1, None], b=[3, 4], t=[4, 3])
    assert _silent(check_parts_sum, df, ["a", "b"], "t", "x") == []


def test_parts_sum_known_exception(monkeypatch):
    monkeypatch.setattr("tuik._validate.KNOWN_EXCEPTIONS", frozenset({("x", 2020, "P0")}))
    df = _frame(a=[1], b=[3], t=[5])
    assert _silent(check_parts_sum, df, ["a", "b"], "t", "x") == []


def test_difference_clean_silent():
    df = _frame(a=[5, 6], b=[2, 1], r=[3, 5])
    assert _silent(check_difference, df, "a", "b", "r", "d") == []


def test_difference_violation_warns():
    df = _frame(a=[5, 6], b=[2, 1], r=[3, 4])
    with pytest.warns(TuikDataWarning, match=r"\(d\).*2020 P1"):
        assert check_difference(df, "a", "b", "r", "d") == [(2020, "P1")]


def test_difference_skips_na():
    # rows 1 and 2 would be flagged if NA were treated as 0
    df = _frame(a=[5, None, 5], b=[2, 1, None], r=[3, 0, 0])
    assert _silent(check_difference, df, "a", "b", "r", "d") == []


def test_difference_known_exception(monkeypatch):
    monkeypatch.setattr("tuik._validate.KNOWN_EXCEPTIONS", frozenset({("d", 2020, "P0")}))
    df = _frame(a=[5], b=[2], r=[9])
    assert _silent(check_difference, df, "a", "b", "r", "d") == []


def _prov_country(prov_vals, country_vals, years=(2020, 2021)):
    prov = pd.DataFrame(
        {
            "year": [y for y in years for _ in prov_vals],
            "v": pd.array(prov_vals * len(years), dtype="Int64"),
        }
    )
    country = pd.DataFrame({"year": list(years), "v": pd.array(country_vals, dtype="Int64")})
    return prov, country


def test_provinces_total_clean_silent():
    prov, country = _prov_country([1, 2], [3, 3])
    assert _silent(check_provinces_total, prov, country, "v", "pt") == []


def test_provinces_total_violation_warns():
    prov, country = _prov_country([1, 2], [3, 4])
    with pytest.warns(TuikDataWarning, match=r"\(pt\).*2021 Türkiye"):
        assert check_provinces_total(prov, country, "v", "pt") == [(2021, "Türkiye")]


def test_provinces_total_unshared_year_skipped():
    prov, country = _prov_country([1, 2], [3, 3])
    prov = pd.concat([prov, prov.assign(year=1999)], ignore_index=True)
    assert _silent(check_provinces_total, prov, country, "v", "pt") == []


def test_provinces_total_all_na_province_year_skipped():
    prov, country = _prov_country([None, None], [5, 5])
    assert _silent(check_provinces_total, prov, country, "v", "pt") == []


def test_provinces_total_partly_na_year_skipped():
    prov, country = _prov_country([1, None], [9, 9])
    assert _silent(check_provinces_total, prov, country, "v", "pt") == []


def test_provinces_total_na_country_skipped():
    prov, country = _prov_country([1, 2], [3, None])
    country.loc[0, "v"] = pd.NA
    assert _silent(check_provinces_total, prov, country, "v", "pt") == []


def test_provinces_total_known_exception(monkeypatch):
    monkeypatch.setattr("tuik._validate.KNOWN_EXCEPTIONS", frozenset({("pt", 2020, "Türkiye")}))
    prov, country = _prov_country([1, 2], [9, 3])
    assert _silent(check_provinces_total, prov, country, "v", "pt") == []


def _rates() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "year": [2023, 2024, 2024],
            "province": ["Adana", "Adana", "Ankara"],
            "rate": pd.array([50.0, 101.0, pd.NA], dtype="Float64"),
            "count": pd.array([1, -2, pd.NA], dtype="Float64"),
        }
    )


def test_check_rate_range() -> None:
    from tuik._validate import check_rate_range

    with pytest.warns(TuikDataWarning, match=r"rate_range_rate\): 2024 Adana"):
        assert check_rate_range(_rates(), "rate") == [(2024, "Adana")]


def test_check_non_negative_int() -> None:
    from tuik._validate import check_non_negative_int

    df = _rates()
    df.loc[0, "count"] = 1.5
    with pytest.warns(TuikDataWarning, match=r"non_negative_int_count\): 2023 Adana, 2024 Adana"):
        check_non_negative_int(df, "count")


def test_check_unique() -> None:
    from tuik._validate import check_unique

    df = _rates()
    df.loc[2, "province"] = "Adana"
    with pytest.warns(TuikDataWarning, match=r"unique\): 2024 Adana"):
        assert check_unique(df, ["year", "province"]) == [(2024, "Adana")]


def test_checks_without_province_label_turkiye() -> None:
    from tuik._validate import check_rate_range

    df = pd.DataFrame({"year": [2024], "rate": [150.0]})
    with pytest.warns(TuikDataWarning, match="2024 Türkiye"):
        check_rate_range(df, "rate")


def test_checks_registry_names() -> None:
    from tuik._validate import CHECKS

    assert set(CHECKS) == {
        "male_female",
        "provinces_sum",
        "provinces_total",
        "parts_sum",
        "difference",
        "age_total",
        "rate_range",
        "non_negative_int",
        "unique",
    }
