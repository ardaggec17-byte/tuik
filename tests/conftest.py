import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest


@pytest.fixture
def tmp_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.setenv("TUIK_CACHE_DIR", str(tmp_path))
    yield tmp_path


_MIGRATION_ROWS = Path(__file__).parent / "fixtures" / "migration_rows.json"


class FakeClient:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows
        self.calls = 0

    def fetch_migration(self, progress: bool = True) -> list[dict[str, Any]]:
        self.calls += 1
        return [dict(r) for r in self.rows]


@pytest.fixture
def migration_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = json.loads(_MIGRATION_ROWS.read_text(encoding="utf-8"))
    return rows


@pytest.fixture
def fake_migration(
    tmp_cache: Path, monkeypatch: pytest.MonkeyPatch, migration_rows: list[dict[str, Any]]
) -> FakeClient:
    client = FakeClient(migration_rows)
    monkeypatch.setattr("tuik._fetch._client", lambda: client)
    return client


_FIXTURES = Path(__file__).parent / "fixtures"


class FakeTableClient:
    """Fake ``NipClient`` exposing ``fetch_table`` backed by HTML fixtures."""

    def __init__(self, tables: dict[str, str]) -> None:
        self.tables = tables
        self.calls: list[tuple[str, str]] = []

    def fetch_table(self, page: str, value: str = "") -> str:
        self.calls.append((page, value))
        if page == "YasGrubunaGoreNufus":
            return self.tables["age:" + value]
        return self.tables[value]


@pytest.fixture
def fake_population(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> FakeTableClient:
    client = FakeTableClient(
        {
            "": (_FIXTURES / "population_turkiye_full.html").read_text(encoding="utf-8"),
            "Hepsi": (_FIXTURES / "population_hepsi.html").read_text(encoding="utf-8"),
            "age:0": (_FIXTURES / "age_all.html").read_text(encoding="utf-8"),
        }
    )
    monkeypatch.setattr("tuik._fetch._client", lambda: client)
    return client


_NIP = _FIXTURES / "nip"


class FakeNipClient:
    """Fake ``NipClient`` serving ``(dataset name, value)`` from recorded NIP fixtures."""

    def __init__(self, tables: dict[tuple[str, str], str]) -> None:
        self.tables = tables
        self.calls: list[tuple[str, str, str | None]] = []

    def fetch_table(self, page: str, value: str = "", name: str | None = None) -> str:
        self.calls.append((page, value, name))
        return self.tables[(name or page, value)]


def _nip_tables() -> dict[tuple[str, str], str]:
    values = {"turkiye": "", "hepsi": "Hepsi"}
    tables: dict[tuple[str, str], str] = {}
    for path in _NIP.glob("*.html"):
        name, suffix = path.stem.rsplit("-", 1)
        tables[(name, values[suffix])] = path.read_text(encoding="utf-8")
    tables[("CinsiyeteGoreNufus", "")] = (_FIXTURES / "population_turkiye_full.html").read_text(
        encoding="utf-8"
    )
    tables[("CinsiyeteGoreNufus", "Hepsi")] = (_FIXTURES / "population_hepsi.html").read_text(
        encoding="utf-8"
    )
    return tables


@pytest.fixture
def fake_nip(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> FakeNipClient:
    client = FakeNipClient(_nip_tables())
    monkeypatch.setattr("tuik._fetch._client", lambda: client)
    return client
