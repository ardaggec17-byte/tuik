"""Live contract test for v0.8 SDMX filters (``tuik.get("DF_…", filters=…)``).

Run with ``pytest -m live``. Needs ``TUIK_API_KEY``; skipped without it. Makes one
structure request, one ``availableconstraint`` request and one small data request.
"""

from __future__ import annotations

import os
import warnings
from collections.abc import Iterator
from pathlib import Path

import pytest

import tuik

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not os.environ.get("TUIK_API_KEY"), reason="TUIK_API_KEY not set"),
]

FLOW = "DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1"


@pytest.fixture(scope="module", autouse=True)
def _live_env(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    cache = tmp_path_factory.mktemp("tuik-live-cache-v08")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("TUIK_CACHE_DIR", str(cache))
        yield cache


def test_filtered_sdmx_table_live() -> None:
    with warnings.catch_warnings():
        # The other receiving bodies are filtered out, so no total is checked.
        warnings.simplefilter("error", tuik.TuikDataWarning)
        df = tuik.get(FLOW, filters={"alici_ortam": "Deniz", "olcu_birimi": "Yüzde"})
    assert "alici_ortam" not in df.columns
    assert df.attrs["constant"]["alici_ortam"] == "Deniz"
    assert df.attrs["filters"] == {"ALICI_ORTAM": ["1"], "UNIT_MEASURE": ["PT"]}
    total = df[(df["period"] == "2002") & (df["aritma_durumu_code"] == "_T")]
    assert list(total["value"]) == [74.8]
