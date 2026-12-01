import warnings

import pandas as pd
import pytest

from tuik._validate import (
    KNOWN_EXCEPTIONS,
    check_age_total,
    check_male_female,
    check_migration_symmetry,
    check_provinces_sum,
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
