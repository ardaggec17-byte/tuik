"""Live contract tests for the v0.6 portal tables (run with ``pytest -m live``).

Each table is requested once per level. Any ``TuikDataWarning`` fails the test.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

import tuik

pytestmark = [
    pytest.mark.live,
    pytest.mark.filterwarnings("error::tuik.errors.TuikDataWarning"),
]


@pytest.fixture(scope="module", autouse=True)
def _live_env(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    cache = tmp_path_factory.mktemp("tuik-live-cache")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("TUIK_CACHE_DIR", str(cache))
        mp.setenv("TUIK_PROGRESS", "0")
        yield cache


def test_education() -> None:
    tr = tuik.education()
    assert tr["year"].min() == 2008 and tr["year"].max() >= 2025
    assert set(tr["education"]) >= {"total", "illiterate", "higher_education"}
    prov = tuik.education(province="all", year=2025)
    assert prov["province_code"].nunique() == 81


def test_place_of_birth() -> None:
    tr = tuik.get("place_of_birth")
    assert tr["year"].min() == 2014
    assert set(tr[tr["birth_province_code"].isna()]["birth_place"]) == {"Yurt dışı", "Bilinmeyen"}
    prov = tuik.get("place_of_birth", province="all", year=2025)
    assert prov["province_code"].nunique() == 81


def test_citizenship() -> None:
    tr = tuik.get("citizenship")
    assert tr["year"].min() == 2012
    prov = tuik.get("citizenship", province="all", year=2025)
    assert prov["province_code"].nunique() == 81


@pytest.mark.parametrize(
    ("name", "first"),
    [
        ("foreign_born_population", 2014),
        ("international_migration_by_country", 2016),
        ("migration_reasons_by_education", 2018),
        ("migration_reasons_by_age", 2018),
    ],
)
def test_country_tables(name: str, first: int) -> None:
    df = tuik.get(name)
    assert df["year"].min() == first and set(df["province"]) == {"Türkiye"}


def test_household_size() -> None:
    tr = tuik.get("household_size")
    assert tr["year"].min() == 2012
    prov = tuik.get("household_size", province="all", year=2025)
    assert prov["province_code"].nunique() == 81


@pytest.mark.parametrize("name", ["dwellings", "dwelling_facilities", "buildings"])
def test_survey_tables(name: str) -> None:
    tr = tuik.get(name)
    assert set(tr["year"]) == {2021}
    prov = tuik.get(name, province="all")
    assert prov["province_code"].nunique() == 81
