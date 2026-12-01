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
