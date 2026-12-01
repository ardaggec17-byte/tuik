"""Live contract tests against the real TÜİK servers (run with ``pytest -m live``).

Each endpoint is requested once per module. Any ``TuikDataWarning`` fails the test, so a
new numeric inconsistency in TÜİK's data shows up here first.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pandas as pd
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


@pytest.fixture(scope="module")
def migration_df(_live_env: Path) -> pd.DataFrame:
    return tuik.migration(refresh=True)


@pytest.fixture(scope="module")
def population_tr(_live_env: Path) -> pd.DataFrame:
    return tuik.population(refresh=True)


@pytest.fixture(scope="module")
def population_all(_live_env: Path) -> pd.DataFrame:
    return tuik.population(province="all", refresh=True)


@pytest.fixture(scope="module")
def age_df(_live_env: Path) -> pd.DataFrame:
    return tuik.population_by_age(refresh=True)


def test_migration_live(migration_df: pd.DataFrame) -> None:
    assert list(migration_df.columns) == [
        "year",
        "origin_code",
        "origin",
        "destination_code",
        "destination",
        "migrants",
    ]
    assert (migration_df.groupby("year").size() == 6480).all()
    assert migration_df.year.min() == 2008


def test_population_live(population_tr: pd.DataFrame, population_all: pd.DataFrame) -> None:
    pr = population_all
    assert (pr[pr.year >= 2000].groupby("year").size() == 81).all()
    assert pr[pr.year >= 2000].province_code.notna().all()
    assert pr[pr.year == 1927].shape[0] == 62
    assert pr[pr.year == 1990].shape[0] == 73
    sums = pr.groupby("year").total.sum()
    tr_total = population_tr.set_index("year").total
    common = sums.index.intersection(tr_total.index)
    assert len(common) > 0
    assert (sums.loc[common] == tr_total.loc[common]).all()


def test_age_live(age_df: pd.DataFrame) -> None:
    latest = age_df[age_df.year == age_df.year.max()]
    assert latest.age_group.iloc[-1] == "85+"
