"""Tests for SDMX filters (``tuik._sdmx_filter``).

``fixtures/sdmx_constraint/atiksu.xml`` is TÜİK's ``availableconstraint`` answer for
DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1 1.0, recorded unchanged on 2026-12-14.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tuik import _sdmx, _sdmx_filter
from tuik._sdmx_filter import available, parse_constraint
from tuik.errors import TuikResponseError

FIX = Path(__file__).parent / "fixtures"
FLOW = "DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1"


def _constraint_xml() -> str:
    return (FIX / "sdmx_constraint" / "atiksu.xml").read_text(encoding="utf-8")


class CountingClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def fetch_constraint(self, dataflow: str, version: str) -> str:
        self.calls.append((dataflow, version))
        return _constraint_xml()


def test_parse_constraint_codes() -> None:
    codes, _ = parse_constraint(_constraint_xml(), "u")
    assert codes["ALICI_ORTAM"] == ["_O", "_T", "1", "2", "3", "4", "6"]
    assert codes["UNIT_MEASURE"] == ["BM3", "PT"]
    assert codes["REF_AREA"] == ["TR"]
    assert "TIME_PERIOD" not in codes


def test_parse_constraint_time_range() -> None:
    _, periods = parse_constraint(_constraint_xml(), "u")
    assert periods == ("1994-01-01", "2024-12-31")


def test_available_is_cached(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = CountingClient()
    monkeypatch.setattr(_sdmx, "_CLIENT", fake)
    first = available(FLOW, "1.0")
    assert available(FLOW, "1.0") == first
    assert fake.calls == [(FLOW, "1.0")]
    available(FLOW, "1.0", refresh=True)
    assert len(fake.calls) == 2


def test_constraint_rejects_doctype() -> None:
    with pytest.raises(TuikResponseError, match="DOCTYPE"):
        parse_constraint('<!DOCTYPE x [<!ENTITY a "b">]><x/>', "u")


def test_constraint_rejects_wrong_root() -> None:
    with pytest.raises(TuikResponseError, match="ContentConstraint"):
        parse_constraint("<x/>", "u")


def test_fetch_constraint_url(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _sdmx.SdmxClient(min_interval=0, backoff=(0, 0, 0, 0))
    seen: list[tuple[str, str]] = []
    monkeypatch.setattr(client, "_get", lambda url, accept: seen.append((url, accept)) or "x")
    assert client.fetch_constraint(FLOW, "1.0") == "x"
    assert seen == [
        (
            f"https://nsiws.tuik.gov.tr/rest/availableconstraint/TR,{FLOW},1.0/all/all/all",
            "application/xml",
        )
    ]
    assert _sdmx_filter.CACHE_DAYS == 7
