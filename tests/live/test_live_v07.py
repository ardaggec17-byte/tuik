"""Live contract test for v0.7 SDMX tables (``tuik.get("DF_…")``).

Run with ``pytest -m live``. Needs ``TUIK_API_KEY``; skipped without it. Makes one
structure request and one small data request.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

import tuik

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not os.environ.get("TUIK_API_KEY"), reason="TUIK_API_KEY not set"),
]

FLOW = "DF_KUMES_HAYVANCILIK_KULUCKAHANE"


@pytest.fixture(scope="module", autouse=True)
def _live_env(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    cache = tmp_path_factory.mktemp("tuik-live-cache-v07")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("TUIK_CACHE_DIR", str(cache))
        yield cache


def test_sdmx_table_live() -> None:
    df = tuik.get(FLOW, start=2015)
    assert list(df.columns) == [
        "period",
        "date",
        "kumes_hayvan_turu",
        "kumes_hayvan_turu_code",
        "is_total",
        "value",
        "status",
    ]
    assert len(df) > 0
    assert df["period"].str.fullmatch(r"\d{4}").all()
    assert (df["date"].dt.year >= 2015).all()
    assert df["value"].notna().any()
    assert df.attrs["constant"]["cografi_kapsam"] == "Türkiye"
    assert df.attrs["source"].endswith(FLOW)
