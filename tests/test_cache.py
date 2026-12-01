from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from tuik._cache import CacheEntry, cache_dir, clear, is_fresh, read, write


def test_roundtrip(tmp_cache: Path) -> None:
    t = datetime(2026, 12, 1, tzinfo=timezone.utc)
    write("k", "çğü payload", t)
    e = read("k")
    assert e is not None and e.payload == "çğü payload" and e.retrieved_at == t


def test_missing(tmp_cache: Path) -> None:
    assert read("nope") is None


@pytest.mark.parametrize(
    "content",
    [
        "",
        "{not json",
        "[]",
        '{"format": 1}',
        '{"format": 99, "retrieved_at": "2026-12-01T00:00:00+00:00", "payload": ""}',
        '{"format": 1, "retrieved_at": "x", "payload": ""}',
        '{"format": 1, "retrieved_at": "2026-12-01T00:00:00", "payload": ""}',
        '{"format": 1, "retrieved_at": "2026-12-01T00:00:00+00:00", "payload": 5}',
    ],
)
def test_corrupt_is_missing(tmp_cache: Path, content: str) -> None:
    (tmp_cache / "k.json").write_text(content, encoding="utf-8")
    assert read("k") is None


def test_freshness() -> None:
    now = datetime.now(timezone.utc)
    assert is_fresh(CacheEntry("x", now - timedelta(days=6)))
    assert not is_fresh(CacheEntry("x", now - timedelta(days=8)))


def test_clear(tmp_cache: Path) -> None:
    write("k", "x", datetime.now(timezone.utc))
    (tmp_cache / "other.txt").write_text("keep", encoding="utf-8")
    clear()
    assert read("k") is None
    assert (tmp_cache / "other.txt").exists()


def test_clear_missing_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TUIK_CACHE_DIR", str(tmp_path / "absent"))
    clear()


def test_write_creates_dir_lazily_and_leaves_no_temp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "sub" / "dir"
    monkeypatch.setenv("TUIK_CACHE_DIR", str(target))
    assert cache_dir() == target and not target.exists()
    write("k", "x", datetime.now(timezone.utc))
    assert [p.name for p in target.iterdir()] == ["k.json"]


def test_write_failure_cleans_temp(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_: object) -> None:
        raise OSError("nope")

    monkeypatch.setattr("tuik._cache.os.replace", boom)
    with pytest.raises(OSError):
        write("k", "x", datetime.now(timezone.utc))
    assert list(tmp_cache.iterdir()) == []


def test_default_dir_without_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TUIK_CACHE_DIR", raising=False)
    assert "tuik" in [p.lower() for p in cache_dir().parts]


@pytest.mark.parametrize("key", ["", "../x", "a/b", "A", "a.b", "a\b", "k "])
def test_bad_keys_rejected(tmp_cache: Path, key: str) -> None:
    with pytest.raises(ValueError):
        read(key)
    with pytest.raises(ValueError):
        write(key, "x", datetime.now(timezone.utc))
