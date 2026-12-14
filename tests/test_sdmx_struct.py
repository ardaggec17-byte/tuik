"""Tests for reading SDMX data structures (``tuik._sdmx_struct``)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import responses

from tuik import _cache, _sdmx, _sdmx_struct
from tuik._sdmx import KEY_ENV, TOKEN_URL, SdmxClient
from tuik._sdmx_struct import STRUCT_BASE, parse_structure, structure
from tuik.errors import TuikResponseError

FIXTURE = Path(__file__).parent / "fixtures" / "sdmx_struct" / "DSD_TARIM_KUMES_HAY.xml"
URL = f"{STRUCT_BASE}/TR/DSD_TARIM_KUMES_HAY/1.1?references=children"


@pytest.fixture
def xml() -> str:
    return FIXTURE.read_text(encoding="utf-8")


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, tmp_cache: Path) -> SdmxClient:
    monkeypatch.setenv(KEY_ENV, "sk-test-NOT-REAL")
    c = SdmxClient(min_interval=0, backoff=(0, 0, 0, 0))
    monkeypatch.setattr(_sdmx, "_CLIENT", c)
    return c


def test_parse_fixture_dimensions(xml: str) -> None:
    s = parse_structure(xml, URL)
    ids = [d.id for d in s.dimensions]
    assert ids == [
        "REF_AREA",
        "FREQ",
        "INDICATOR",
        "KUMES_HY_TURU",
        "KUMES_HY_URUN",
        "KUMES_KULUCKAP",
        "AY_ARALIGI",
        "DEGISIM",
    ]
    area = s.dimensions[0]
    assert area.name_tr == "Coğrafi Kapsam"
    assert area.labels["TR"] == "Türkiye"
    assert "TIME_PERIOD" not in ids
    assert s.name_tr.startswith("Kümes Hayvancılığı")


def test_parents_from_codelist(xml: str) -> None:
    area = parse_structure(xml, URL).dimensions[0]
    assert "TR" not in area.parents
    assert all(isinstance(p, str) and p for p in area.parents.values())


def test_obs_status_labels(xml: str) -> None:
    s = parse_structure(xml, URL)
    assert "OBS_STATUS" in s.attributes
    assert s.attributes["OBS_STATUS"]["A"]  # a Turkish label for "normal value"
    assert any(ch in "çğıöşüÇĞİÖŞÜ" for ch in "".join(s.attributes["OBS_STATUS"].values()))


def test_structure_rejects_doctype() -> None:
    bad = '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>'
    with pytest.raises(TuikResponseError, match="DOCTYPE"):
        parse_structure(bad, URL)


def test_structure_rejects_wrong_root() -> None:
    with pytest.raises(TuikResponseError, match="Structure"):
        parse_structure("<x/>", URL)


def test_structure_cached_for_30_days(client: SdmxClient, xml: str) -> None:
    with responses.RequestsMock() as rsps:
        rsps.post(TOKEN_URL, json={"access_token": "t", "expires_in": 300})
        rsps.get(URL, body=xml)
        first = structure("DSD_TARIM_KUMES_HAY", "1.1")
        assert len(rsps.calls) == 2
    with responses.RequestsMock() as rsps:
        assert structure("DSD_TARIM_KUMES_HAY", "1.1") == first  # no request
    old = datetime.now(timezone.utc) - timedelta(days=29)
    entry = _cache.read("sdmx-struct2-dsd-tarim-kumes-hay-v1-1")
    assert entry is not None
    _cache.write("sdmx-struct2-dsd-tarim-kumes-hay-v1-1", entry.payload, old)
    with responses.RequestsMock() as rsps:
        assert structure("DSD_TARIM_KUMES_HAY", "1.1") == first  # 29 days: still fresh
    with responses.RequestsMock() as rsps:
        rsps.get(URL, body=xml)
        assert structure("DSD_TARIM_KUMES_HAY", "1.1", refresh=True) == first
        assert len(rsps.calls) == 1


def test_structure_cache_key_includes_version(client: SdmxClient, xml: str) -> None:
    with responses.RequestsMock() as rsps:
        rsps.post(TOKEN_URL, json={"access_token": "t", "expires_in": 300})
        rsps.get(URL, body=xml)
        structure("DSD_TARIM_KUMES_HAY", "1.1")
    with responses.RequestsMock() as rsps:
        rsps.get(URL.replace("/1.1?", "/1.2?"), body=xml)
        structure("DSD_TARIM_KUMES_HAY", "1.2")
        assert len(rsps.calls) == 1


def test_fetch_structure_accept_header(client: SdmxClient, xml: str) -> None:
    with responses.RequestsMock() as rsps:
        rsps.post(TOKEN_URL, json={"access_token": "t", "expires_in": 300})
        rsps.get(URL, body=xml)
        assert client.fetch_structure("DSD_TARIM_KUMES_HAY", "1.1") == xml
        assert "structure+xml" in rsps.calls[1].request.headers["Accept"]
        assert rsps.calls[1].request.headers["Authorization"] == "Bearer t"


def test_module_exports() -> None:
    assert _sdmx_struct.CACHE_DAYS == 30


def test_english_dimension_names_and_labels(xml: str) -> None:
    s = parse_structure(xml, URL)
    poultry = next(d for d in s.dimensions if d.id == "KUMES_HY_TURU")
    assert poultry.name_en == "Poultry Type"
    assert poultry.name_en != poultry.name_tr
    assert poultry.labels_en["1_6"] == "Turkey"
    assert poultry.labels["1_6"] == "Hindi"
    assert poultry.label("1_6", "en") == "Turkey"
    assert poultry.label("1_6", "tr") == "Hindi"
    assert poultry.name("en") == "Poultry Type"
    assert s.attributes_en["OBS_STATUS"]["M"] == "Missing value; data cannot exist"


def test_label_falls_back_to_turkish_then_code() -> None:
    dim = _sdmx_struct.Dimension("X", "İks", labels={"1": "Bir"})
    assert dim.label("1", "en") == "Bir"
    assert dim.label("9", "en") == "9"
    assert dim.name("en") == "İks"


def test_structure_cache_key_changed() -> None:
    assert _sdmx_struct._key("DSD_X", "1.0").startswith("sdmx-struct2-")
