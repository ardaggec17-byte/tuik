"""Small on-disk cache: one JSON file per key (never pickle)."""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from platformdirs import user_cache_dir

_FORMAT = 1
_KEY_RE = re.compile(r"[a-z0-9-]+")


@dataclass(frozen=True)
class CacheEntry:
    payload: str
    retrieved_at: datetime  # tz-aware UTC


def cache_dir() -> Path:
    """Cache directory, resolved at call time (``TUIK_CACHE_DIR`` overrides)."""
    env = os.environ.get("TUIK_CACHE_DIR")
    return Path(env) if env else Path(user_cache_dir("tuik"))


def _path(key: str) -> Path:
    if not _KEY_RE.fullmatch(key):
        raise ValueError(f"invalid cache key {key!r}: only [a-z0-9-] allowed")
    return cache_dir() / f"{key}.json"


def read(key: str) -> CacheEntry | None:
    """Return the cached entry, or None if missing or unusable."""
    path = _path(key)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("format") != _FORMAT:
            return None
        payload = data.get("payload")
        stamp = data.get("retrieved_at")
        if not isinstance(payload, str) or not isinstance(stamp, str):
            return None
        retrieved_at = datetime.fromisoformat(stamp)
    except (OSError, ValueError):  # includes JSONDecodeError, UnicodeDecodeError
        return None
    if retrieved_at.tzinfo is None:
        return None
    return CacheEntry(payload, retrieved_at.astimezone(timezone.utc))


def is_fresh(entry: CacheEntry, max_age: timedelta = timedelta(days=7)) -> bool:
    return datetime.now(timezone.utc) - entry.retrieved_at <= max_age


def write(key: str, payload: str, retrieved_at: datetime) -> None:
    """Atomically write an entry (temp file in the same directory + replace)."""
    path = _path(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(
        {"format": _FORMAT, "retrieved_at": retrieved_at.isoformat(), "payload": payload},
        ensure_ascii=False,
    )
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tuik-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(body)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def clear() -> None:
    """Remove this package's cache files; leave anything else alone."""
    directory = cache_dir()
    if not directory.is_dir():
        return
    for path in directory.glob("*.json"):
        if _KEY_RE.fullmatch(path.stem):
            try:
                path.unlink()
            except OSError:
                pass
