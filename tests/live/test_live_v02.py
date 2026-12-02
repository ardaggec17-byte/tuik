"""Live contract tests for the v0.2 topic functions and ``datasets()``.

Run with ``pytest -m live``. For each function the country table is fetched first, so
the province-total consistency checks are exercised when the province table follows.
Any ``TuikDataWarning`` fails the test.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import pandas as pd
import pytest

import tuik

pytestmark = [
    pytest.mark.live,
    pytest.mark.filterwarnings("error::tuik.errors.TuikDataWarning"),
]

TOPIC_FUNCTIONS = [
    "births",
    "deaths",
    "marriages",
    "divorces",
    "migration_summary",
    "international_migration",
    "migration_reasons",
    "population_indicators",
    "age_dependency",
    "households",
    "marital_status",
    "foreign_population",
]

# (function, year) -> number of provinces missing from the source's province table
# in years that should otherwise have all 81.
DOCUMENTED_GAPS: dict[tuple[str, int], int] = {}


@pytest.fixture(scope="module", autouse=True)
def _live_env(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    cache = tmp_path_factory.mktemp("tuik-live-cache-v02")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("TUIK_CACHE_DIR", str(cache))
        mp.setenv("TUIK_PROGRESS", "0")
        yield cache


def _check_frame(df: pd.DataFrame, level: str) -> None:
    assert list(df.columns[:4]) == ["year", "level", "province_code", "province"]
    assert str(df["year"].dtype) == "int64"
    assert str(df["province_code"].dtype) == "Int64"
    assert len(df) > 0
    assert (df["level"] == level).all()


@pytest.mark.parametrize("name", TOPIC_FUNCTIONS)
def test_topic_function_live(name: str) -> None:
    func: Callable[..., pd.DataFrame] = getattr(tuik, name)
    country = func(refresh=True)  # country first: arms province-total checks
    _check_frame(country, "country")
    assert country["province_code"].isna().all()

    prov = func(province="all", refresh=True)
    _check_frame(prov, "province")

    modern = prov[prov["year"] >= 2009]
    assert len(modern) > 0
    assert modern["province_code"].notna().all()
    counts = modern.groupby("year")["province"].nunique()
    for year, n in counts.items():
        expected = 81 - DOCUMENTED_GAPS.get((name, int(year)), 0)
        assert n == expected, f"{name} {year}: {n} provinces, expected {expected}"
    # older years: never more than 81 provinces, all named
    older = prov[prov["year"] < 2009]
    if len(older):
        assert (older.groupby("year")["province"].nunique() <= 81).all()
        assert older["province"].notna().all()


def test_datasets_live() -> None:
    df = tuik.datasets()
    assert len(df) == 50
