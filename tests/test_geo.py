"""Tests for tuik.province_shapes().

The fixtures are synthetic squares in the format of TÜİK's ``nuts3.json``
(properties duzeyKodu / bolgeKodu / nutsKodu / name / ad, CRS84). No TÜİK
geometry is stored in the repository.
"""

import builtins
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

import tuik
from tuik import _cache
from tuik.errors import TuikConnectionError, TuikDataWarning, TuikResponseError

gpd = pytest.importorskip("geopandas")

from conftest import FakeNipClient, _nip_tables
from tuik.geo import GEO_URL

_KEY = "geo-provinces"


def make_geo_payload(
    *,
    wrap_types: bool = False,
    drop: int | None = None,
    dup: int | None = None,
    empty: int | None = None,
    code_override: dict[int, Any] | None = None,
    nuts_override: dict[int, str] | None = None,
    nuts2_override: dict[int, str] | None = None,
    coords_override: dict[int, Any] | None = None,
) -> str:
    """A FeatureCollection of one 0.1° square per province, in TÜİK's format."""
    table = tuik.provinces()
    features = []
    for _, row in table.iterrows():
        code = int(row["province_code"])
        if code == drop:
            continue
        x, y = 26 + (code % 20) * 0.5, 36 + (code // 20) * 0.5
        ring = [[x, y], [x + 0.1, y], [x + 0.1, y + 0.1], [x, y + 0.1], [x, y]]
        coords: Any = [] if code == empty else [[ring]]
        coords = (coords_override or {}).get(code, coords)
        duzey: Any = (code_override or {}).get(code, str(code))
        feature = {
            "type": ["Feature"] if wrap_types else "Feature",
            "properties": {
                "duzeyKodu": duzey,
                "bolgeKodu": (nuts2_override or {}).get(code, row["nuts2"]),
                "nutsKodu": (nuts_override or {}).get(code, row["nuts3"]),
                "name": "MU�",
                "ad": "MU�",
            },
            "geometry": {"type": "MultiPolygon", "coordinates": coords},
        }
        features.append(feature)
        if code == dup:
            features.append(feature)
    doc = {
        "type": ["FeatureCollection"] if wrap_types else "FeatureCollection",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "features": features,
    }
    return json.dumps(doc)


class FakeGeoClient(FakeNipClient):
    """Fake client serving the geo file plus the recorded NIP tables."""

    def __init__(self, payload: str) -> None:
        super().__init__(_nip_tables())
        self.payload = payload
        self.offline = False
        self.geo_calls: list[str] = []

    def fetch_json_file(self, url: str) -> str:
        self.geo_calls.append(url)
        if self.offline:
            raise TuikConnectionError("offline")
        return self.payload


@pytest.fixture
def fake_geo(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> FakeGeoClient:
    client = FakeGeoClient(make_geo_payload())
    monkeypatch.setattr("tuik._fetch._client", lambda: client)
    return client


def test_columns_dtypes_order_crs(fake_geo: FakeGeoClient) -> None:
    gdf = tuik.province_shapes()
    assert isinstance(gdf, gpd.GeoDataFrame)
    assert list(gdf.columns) == ["province_code", "province", "nuts1", "nuts2", "nuts3", "geometry"]
    assert gdf["province_code"].dtype == "Int64"
    assert len(gdf) == 81
    assert gdf["province_code"].tolist() == list(range(1, 82))
    assert gdf.crs.to_epsg() == 4326
    assert fake_geo.geo_calls == [GEO_URL]


def test_names_from_package_table(fake_geo: FakeGeoClient) -> None:
    gdf = tuik.province_shapes().set_index("province_code")
    assert gdf.loc[49, "province"] == "Muş"
    assert gdf.loc[34, "province"] == "İstanbul"
    assert gdf.loc[63, "province"] == "Şanlıurfa"
    table = tuik.provinces().set_index("province_code")
    assert gdf.loc[34, "nuts3"] == table.loc[34, "nuts3"]
    assert gdf.loc[34, "nuts1"] == table.loc[34, "nuts1"]


def test_attrs_and_cite(fake_geo: FakeGeoClient) -> None:
    gdf = tuik.province_shapes()
    assert gdf.attrs["source"] == "TÜİK Coğrafi İstatistik Portalı"
    assert gdf.attrs["source_url"] == GEO_URL
    assert GEO_URL in tuik.cite(gdf)


def test_cached_second_call_makes_no_request(fake_geo: FakeGeoClient) -> None:
    tuik.province_shapes()
    tuik.province_shapes()
    assert len(fake_geo.geo_calls) == 1


def test_refresh_redownloads(fake_geo: FakeGeoClient) -> None:
    tuik.province_shapes()
    tuik.province_shapes(refresh=True)
    assert len(fake_geo.geo_calls) == 2


def test_stale_fallback_single_warning(fake_geo: FakeGeoClient) -> None:
    old = datetime.now(timezone.utc) - timedelta(days=30)
    _cache.write(_KEY, make_geo_payload(), old)
    fake_geo.offline = True
    with pytest.warns(UserWarning) as rec:
        gdf = tuik.province_shapes()
    stale = [w for w in rec if str(w.message).startswith("Could not reach TÜİK")]
    assert len(stale) == 1
    assert len(rec) == 1
    assert len(gdf) == 81


@pytest.mark.parametrize(
    "payload",
    [
        make_geo_payload(drop=81),
        make_geo_payload(dup=6),
        make_geo_payload(empty=34),
        make_geo_payload(code_override={6: "Ankara"}),
        make_geo_payload(coords_override={1: [[[1]]]}),
        "not json",
        json.dumps({"type": "Feature", "features": []}),
    ],
    ids=[
        "80-features",
        "duplicate",
        "empty-geometry",
        "non-int-code",
        "malformed-coordinates",
        "not-json",
        "not-fc",
    ],
)
def test_structural_errors_not_cached(fake_geo: FakeGeoClient, payload: str) -> None:
    fake_geo.payload = payload
    with pytest.raises(TuikResponseError):
        tuik.province_shapes()
    assert _cache.read(_KEY) is None


def test_array_wrapped_types_repaired(fake_geo: FakeGeoClient) -> None:
    fake_geo.payload = make_geo_payload(wrap_types=True)
    assert len(tuik.province_shapes()) == 81


def test_nuts_mismatch_warns(fake_geo: FakeGeoClient) -> None:
    fake_geo.payload = make_geo_payload(nuts_override={6: "TR999"})
    with pytest.warns(TuikDataWarning, match="6"):
        gdf = tuik.province_shapes()
    table = tuik.provinces().set_index("province_code")
    assert gdf.set_index("province_code").loc[6, "nuts3"] == table.loc[6, "nuts3"]


def test_result_is_a_copy(fake_geo: FakeGeoClient) -> None:
    first = tuik.province_shapes()
    first.loc[0, "province"] = "X"
    first.loc[0, "geometry"] = None
    second = tuik.province_shapes()
    assert second.loc[0, "province"] == "Adana"
    assert second.loc[0, "geometry"] is not None


def test_missing_geopandas_raises_before_download(
    fake_geo: FakeGeoClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_import = builtins.__import__

    def no_geopandas(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "geopandas" or name.startswith("geopandas."):
            raise ImportError("No module named 'geopandas'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_geopandas)
    with pytest.raises(ImportError, match=r'pip install "tuik\[geo\]"'):
        tuik.province_shapes()
    assert fake_geo.geo_calls == []


def test_import_tuik_without_geopandas() -> None:
    code = (
        "import builtins\n"
        "real = builtins.__import__\n"
        "def block(name, *a, **k):\n"
        "    if name.split('.')[0] in ('geopandas', 'shapely', 'pyproj'):\n"
        "        raise ImportError(name)\n"
        "    return real(name, *a, **k)\n"
        "builtins.__import__ = block\n"
        "import tuik\n"
        "assert callable(tuik.province_shapes)\n"
    )
    src = str(Path(__file__).parents[1] / "src")
    result = subprocess.run(
        [sys.executable, "-c", code],
        env={"PYTHONPATH": src, "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_merge_with_migration_summary(fake_geo: FakeGeoClient) -> None:
    net = tuik.migration_summary(province="all")
    net = net[net["year"] == net["year"].max()]
    merged = tuik.province_shapes().merge(net, on=["province_code", "province"])
    assert len(merged) == 81
    assert "province_x" not in merged.columns
    assert merged["net"].notna().all()


def test_malformed_refresh_keeps_good_cache(fake_geo: FakeGeoClient) -> None:
    tuik.province_shapes()
    good = _cache.read(_KEY)
    fake_geo.payload = make_geo_payload(coords_override={1: [[[1]]]})
    with pytest.raises(TuikResponseError):
        tuik.province_shapes(refresh=True)
    entry = _cache.read(_KEY)
    assert entry is not None and good is not None
    assert entry.payload == good.payload


def test_nuts2_mismatch_warns(fake_geo: FakeGeoClient) -> None:
    fake_geo.payload = make_geo_payload(nuts2_override={6: "TR99"})
    with pytest.warns(TuikDataWarning, match="nuts2"):
        gdf = tuik.province_shapes()
    table = tuik.provinces().set_index("province_code")
    assert gdf.set_index("province_code").loc[6, "nuts2"] == table.loc[6, "nuts2"]


def test_broken_geopandas_keeps_cause(
    fake_geo: FakeGeoClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_import = builtins.__import__

    def broken(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "geopandas":
            raise ImportError("DLL load failed while importing _proj")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", broken)
    with pytest.raises(ImportError) as info:
        tuik.province_shapes()
    assert "DLL load failed" in str(info.value.__cause__)
