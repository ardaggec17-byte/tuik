"""Live contract tests for the v0.3 name functions and the v0.2 province totals.

Run with ``pytest -m live``. Traffic is kept small: name tests fetch only the latest
year, and the v0.2 functions are fetched once at each level. Any ``TuikDataWarning``
fails the test.
"""

from __future__ import annotations

import warnings
from collections.abc import Callable, Iterator
from pathlib import Path

import pandas as pd
import pytest

import tuik
from tuik import names as _names_mod
from tuik.errors import TuikDataWarning

pytestmark = [pytest.mark.live]

NAME_FUNCTIONS = ["baby_names", "common_names", "common_surnames"]
_KIND = {"baby_names": "baby", "common_names": "common", "common_surnames": "surname"}

# v0.2 functions that gained province-total checks in v0.3.
TOTALS_FUNCTIONS = [
    "migration_summary",
    "international_migration",
    "migration_reasons",
    "marital_status",
]


@pytest.fixture(scope="module", autouse=True)
def _live_env(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    cache = tmp_path_factory.mktemp("tuik-live-cache-v03")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("TUIK_CACHE_DIR", str(cache))
        mp.setenv("TUIK_PROGRESS", "0")
        yield cache


@pytest.fixture(autouse=True)
def _data_warnings_are_errors() -> Iterator[None]:
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        yield


def _latest_year(name: str) -> int:
    """Latest year from the source's year list (cached, so the call below reuses it)."""
    years = _names_mod._available_years(_names_mod._KINDS[_KIND[name]], False)
    return max(years)


def _group_keys(name: str) -> list[str]:
    return ["year", "province", "sex"] if name != "common_surnames" else ["year", "province"]


def _check_ranks(df: pd.DataFrame, name: str) -> None:
    for key, g in df.groupby(_group_keys(name)):
        assert (g["rank"] == 1).any(), f"{name} {key}: no rank-1 row"
        assert g["rank"].between(1, 30).all()
        assert (g["count"] > 0).all()


@pytest.mark.parametrize("name", NAME_FUNCTIONS)
def test_names_live(name: str) -> None:
    func: Callable[..., pd.DataFrame] = getattr(tuik, name)
    year = _latest_year(name)

    country = func(year=year)
    assert len(country) > 0
    assert (country["year"] == year).all()
    assert (country["level"] == "country").all()
    assert country["province_code"].isna().all()
    assert (country["province"] == "Türkiye").all()
    if name == "common_surnames":
        assert len(country) >= 30
    else:
        sizes = country.groupby("sex").size()
        assert set(sizes.index) == {"male", "female"}
        assert (sizes >= 30).all(), f"{name} {year}: {sizes.to_dict()}"
    _check_ranks(country, name)

    prov = func(province="all", year=year)
    assert (prov["year"] == year).all()
    assert (prov["level"] == "province").all()
    assert prov["province_code"].notna().all()
    assert prov["province"].nunique() == 81
    assert set(prov["province_code"]) == set(range(1, 82))
    if name != "common_surnames":
        assert (prov.groupby("province")["sex"].nunique() == 2).all()
    _check_ranks(prov, name)


def test_common_surnames_refresh_live() -> None:
    year = _latest_year("common_surnames")
    df = tuik.common_surnames(year=year, refresh=True)
    assert len(df) >= 30
    assert (df["year"] == year).all()
    _check_ranks(df, "common_surnames")


@pytest.mark.parametrize("name", TOTALS_FUNCTIONS)
def test_province_totals_live(name: str) -> None:
    func: Callable[..., pd.DataFrame] = getattr(tuik, name)
    country = func()  # country first: arms the fresh-cache province-total checks
    assert len(country) > 0
    assert (country["level"] == "country").all()
    year = int(country["year"].max())

    prov = func(province="all", year=year)
    assert len(prov) > 0
    assert (prov["year"] == year).all()
    assert (prov["level"] == "province").all()
    assert prov["province"].nunique() == 81
