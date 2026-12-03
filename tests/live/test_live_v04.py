"""Live contract tests for v0.4 province boundaries.

Run with ``pytest -m live``. Downloads TÜİK's province boundary file once and the
province-level internal migration table once. Any ``TuikDataWarning`` fails the test.
"""

from __future__ import annotations

import warnings
from collections.abc import Iterator
from pathlib import Path

import pytest

import tuik
from tuik.errors import TuikDataWarning

pytestmark = [pytest.mark.live]

gpd = pytest.importorskip("geopandas")


@pytest.fixture(scope="module", autouse=True)
def _live_env(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    cache = tmp_path_factory.mktemp("tuik-live-cache-v04")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("TUIK_CACHE_DIR", str(cache))
        mp.setenv("TUIK_PROGRESS", "0")
        yield cache


@pytest.fixture(autouse=True)
def _data_warnings_are_errors() -> Iterator[None]:
    with warnings.catch_warnings():
        warnings.simplefilter("error", TuikDataWarning)
        yield


def test_province_shapes_live() -> None:
    gdf = tuik.province_shapes(refresh=True)
    assert len(gdf) == 81
    assert gdf.crs.to_epsg() == 4326
    points = gdf.geometry.representative_point()
    assert gdf.geometry.contains(points).all()
    by_code = dict(zip(gdf["province_code"], points, strict=True))
    istanbul, van = by_code[34], by_code[65]
    assert 28 <= istanbul.x <= 30 and 40.8 <= istanbul.y <= 41.6
    assert 42 <= van.x <= 44.5


def test_merge_with_migration_summary_live() -> None:
    net = tuik.migration_summary(province="all")
    net = net[net["year"] == net["year"].max()]
    merged = tuik.province_shapes().merge(net, on=["province_code", "province"])
    assert len(merged) == 81
    assert merged["net"].notna().all()
