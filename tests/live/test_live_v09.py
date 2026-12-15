"""Live contract test for v0.9 (table list, quality, revisions, bulk download).

Run with ``pytest -m live``. Needs ``TUIK_API_KEY``; skipped without it. Makes two list
requests, one structure request and two small data requests.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest

import tuik

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not os.environ.get("TUIK_API_KEY"), reason="TUIK_API_KEY not set"),
    pytest.mark.filterwarnings("ignore::tuik.TuikDataWarning"),
]

FLOW = "DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1"


@pytest.fixture(scope="module", autouse=True)
def _live_env(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    cache = tmp_path_factory.mktemp("tuik-live-cache-v09")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("TUIK_CACHE_DIR", str(cache))
        yield cache


def test_table_list_live() -> None:
    changes = tuik.update_catalog()
    assert isinstance(changes, pd.DataFrame)
    found = tuik.search("atıksu", as_frame=True)
    assert found is not None and FLOW in set(found["id"])


def test_one_table_through_all_functions_live(tmp_path: Path) -> None:
    result = tuik.download(FLOW, tmp_path)
    assert list(result["status"]) == ["saved"]
    assert (tmp_path / f"{FLOW}.csv").stat().st_size > 1000
    report = tuik.quality(FLOW)  # from the cache
    assert report.attrs["summary"]["rows"] == result["rows"].iloc[0]
    # The same data downloaded twice within a minute has no revisions.
    assert tuik.revisions(FLOW, refresh=True).empty
