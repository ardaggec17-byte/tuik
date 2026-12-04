"""Live contract tests for v0.5 inflation and unemployment (TÜİK SDMX service).

Run with ``pytest -m live``. Needs ``TUIK_API_KEY``; skipped without it. Makes two
data requests (12.5 s apart). Any ``TuikDataWarning`` fails the test. The checked
values are as published on 2026-12-04; update them if TÜİK revises the series.
"""

from __future__ import annotations

import os
import warnings
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest

import tuik
from tuik.errors import TuikDataWarning

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not os.environ.get("TUIK_API_KEY"), reason="TUIK_API_KEY not set"),
]


@pytest.fixture(scope="module", autouse=True)
def _live_env(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    cache = tmp_path_factory.mktemp("tuik-live-cache-v05")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("TUIK_CACHE_DIR", str(cache))
        yield cache


@pytest.fixture(autouse=True)
def _data_warnings_are_errors() -> Iterator[None]:
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        yield


def test_live_inflation() -> None:
    df = tuik.inflation(refresh=True)
    assert df["date"].iloc[0] == pd.Timestamp("2005-01-01")
    assert df["date"].iloc[-1] >= pd.Timestamp("2026-11-01")
    nov = df.set_index("date").loc["2026-11-01"]
    assert nov["cpi"] == 142.33
    assert nov["monthly_change"] == 1.11
    assert nov["annual_change"] == 30.08


def test_live_unemployment() -> None:
    df = tuik.unemployment(refresh=True)
    assert df["date"].iloc[0] == pd.Timestamp("2005-01-01")
    oct_ = df.set_index("date").loc["2026-10-01"]
    assert oct_["unemployment_rate_sa"] == 8.3
    assert oct_["unemployment_rate"] == 8.1


def test_live_merge() -> None:
    merged = tuik.inflation().merge(tuik.unemployment(), on="date")
    assert merged["date"].is_unique
    assert len(merged) >= 262
