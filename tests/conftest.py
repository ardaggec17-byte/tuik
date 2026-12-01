from collections.abc import Iterator
from pathlib import Path

import pytest


@pytest.fixture
def tmp_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.setenv("TUIK_CACHE_DIR", str(tmp_path))
    yield tmp_path
