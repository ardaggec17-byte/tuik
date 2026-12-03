"""Province boundaries for maps, from the TÜİK geographic statistics portal.

The boundary file is downloaded from TÜİK on first use and cached like every
other dataset; it is never shipped with the package. Province names and NUTS
codes come from the package's own province table, because the Turkish letters
in the file's names are corrupted.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import pandas as pd

from tuik import _fetch
from tuik._fetch import collects_stale
from tuik._validate import _report
from tuik.errors import TuikResponseError
from tuik.provinces import provinces

if TYPE_CHECKING:
    import geopandas

GEO_URL = "https://cip.tuik.gov.tr/assets/geometri/nuts3.json"
_KEY = "geo-provinces"
_SOURCE = "TÜİK Coğrafi İstatistik Portalı"
_POLYGONS = ("Polygon", "MultiPolygon")
_INSTALL_HINT = 'province_shapes() needs geopandas: pip install "tuik[geo]"'


def _bad(problem: str) -> TuikResponseError:
    return TuikResponseError(f"Unexpected province boundary file from {GEO_URL}: {problem}")


def _unwrap(value: Any) -> Any:
    """Some TÜİK geo files wrap ``type`` values in a one-element list."""
    if isinstance(value, list) and len(value) == 1:
        return value[0]
    return value


def _features(payload: str) -> list[tuple[int, dict[str, Any], dict[str, Any]]]:
    """Return ``(code, properties, geometry)`` per feature; raise on structural problems."""
    try:
        doc = json.loads(payload)
    except ValueError as exc:
        raise _bad(f"not JSON ({exc})") from None
    if not isinstance(doc, dict) or _unwrap(doc.get("type")) != "FeatureCollection":
        raise _bad("not a GeoJSON FeatureCollection")
    raw = doc.get("features")
    if not isinstance(raw, list):
        raise _bad("no features list")
    out: list[tuple[int, dict[str, Any], dict[str, Any]]] = []
    for feature in raw:
        props = feature.get("properties") if isinstance(feature, dict) else None
        geom = feature.get("geometry") if isinstance(feature, dict) else None
        if not isinstance(props, dict) or not isinstance(geom, dict):
            raise _bad("feature without properties or geometry")
        code = props.get("duzeyKodu")
        if not (isinstance(code, int) or (isinstance(code, str) and code.isdigit())):
            raise _bad(f"province code {code!r} is not an integer")
        geom = {**geom, "type": _unwrap(geom.get("type"))}
        if geom["type"] not in _POLYGONS or not geom.get("coordinates"):
            raise _bad(f"province {code}: empty or non-polygon geometry")
        out.append((int(code), props, geom))
    codes = sorted(c for c, _, _ in out)
    if codes != list(range(1, 82)):
        missing = sorted(set(range(1, 82)) - set(codes))
        dups = sorted({c for c in codes if codes.count(c) > 1})
        raise _bad(f"expected provinces 1..81 once each (missing {missing}, duplicated {dups})")
    return out


@collects_stale
def province_shapes(refresh: bool = False) -> geopandas.GeoDataFrame:
    """Boundaries of the 81 provinces as a GeoDataFrame (WGS 84, EPSG:4326).

    Columns: ``province_code`` (Int64), ``province``, ``nuts1``, ``nuts2``,
    ``nuts3`` and ``geometry``, one row per province sorted by code. Join it with
    any province-level table on ``["province_code", "province"]`` and draw it with
    ``.plot(column)`` or ``.explore(column)``. Requires ``pip install "tuik[geo]"``.

    The file comes from the TÜİK geographic statistics portal; it is downloaded
    on first use and cached for 7 days. ``refresh=True`` downloads it again.
    """
    try:
        import geopandas as gpd
        from shapely.geometry import shape
    except ImportError:
        raise ImportError(_INSTALL_HINT) from None

    payload, retrieved_at = _fetch.get_raw(
        _KEY, lambda: _fetch._client().fetch_json_file(GEO_URL), refresh, validate=_features
    )
    features = sorted(_features(payload), key=lambda f: f[0])

    table = provinces().set_index("code")
    mismatched = [
        (code, f"file {props.get('nutsKodu')} vs {table.loc[code, 'nuts3']!s}")
        for code, props, _ in features
        if props.get("nutsKodu") is not None and props.get("nutsKodu") != table.loc[code, "nuts3"]
    ]
    _report("nuts3_matches_package", mismatched)

    codes = [code for code, _, _ in features]
    frame = pd.DataFrame(
        {
            "province_code": pd.array(codes, dtype="Int64"),
            "province": [table.loc[c, "name"] for c in codes],
            "nuts1": [table.loc[c, "nuts1"] for c in codes],
            "nuts2": [table.loc[c, "nuts2"] for c in codes],
            "nuts3": [table.loc[c, "nuts3"] for c in codes],
        }
    )
    geometry = [shape(g) for _, _, g in features]
    gdf = gpd.GeoDataFrame(frame, geometry=geometry, crs="EPSG:4326")
    gdf = _fetch.attach_attrs(gdf, GEO_URL, retrieved_at)
    gdf.attrs["source"] = _SOURCE
    return gdf
