"""Small on-disk cache: one JSON file per key, or a gzip CSV for tables (never pickle)."""

from __future__ import annotations

import gzip
import json
import os
import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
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


def _atomic(path: Path, write: Callable[[Path], None]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tuik-", suffix=".tmp")
    os.close(fd)
    try:
        write(Path(tmp))
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _frame_paths(key: str) -> tuple[Path, Path]:
    base = _path(key)
    return base.with_name(f"{key}.csv.gz"), base.with_name(f"{key}.meta.json")


def write_frame(key: str, df: pd.DataFrame, retrieved_at: datetime) -> None:
    """Atomically cache a table as gzip CSV plus a JSON file with dtypes and attrs."""
    data, meta = _frame_paths(key)
    body = json.dumps(
        {
            "format": _FORMAT,
            "retrieved_at": retrieved_at.isoformat(),
            "columns": list(df.columns),
            "dtypes": [str(t) for t in df.dtypes],
            "attrs": df.attrs,
        },
        ensure_ascii=False,
    )

    def write_csv(tmp: Path) -> None:
        with gzip.open(tmp, "wt", encoding="utf-8", newline="", compresslevel=6) as fh:
            df.to_csv(fh, index=False, date_format="%Y-%m-%d")

    _atomic(data, write_csv)  # data first: a meta file never points at a missing table

    def write_meta(tmp: Path) -> None:
        tmp.write_text(body, encoding="utf-8")

    _atomic(meta, write_meta)


def read_frame(key: str) -> tuple[pd.DataFrame, datetime] | None:
    """Return the cached ``(table, retrieved_at)``, or None if missing or unusable."""
    data, meta = _frame_paths(key)
    try:
        info = json.loads(meta.read_text(encoding="utf-8"))
        if not isinstance(info, dict) or info.get("format") != _FORMAT:
            return None
        retrieved_at = datetime.fromisoformat(info["retrieved_at"])
        columns, dtypes = info["columns"], info["dtypes"]
        with gzip.open(data, "rt", encoding="utf-8", newline="") as fh:
            df = pd.read_csv(fh, dtype=str, keep_default_na=False)
        if list(df.columns) != columns or retrieved_at.tzinfo is None:
            return None
        for column, dtype in zip(columns, dtypes):
            text = df[column]
            if dtype.startswith("datetime64"):
                df[column] = pd.to_datetime(text.replace("", None)).astype(dtype)
            elif dtype == "bool":
                df[column] = text == "True"
            elif dtype.startswith(("float", "int")):
                df[column] = pd.to_numeric(text.replace("", None)).astype(dtype)
            else:  # text: "object", or "str" on pandas 3
                df[column] = text.astype(object if dtype == "object" else dtype)
        df.attrs = info.get("attrs") or {}
    except (OSError, ValueError, KeyError, TypeError, EOFError):
        return None
    return df, retrieved_at.astimezone(timezone.utc)


def clear() -> None:
    """Remove this package's cache files; leave anything else alone."""
    directory = cache_dir()
    if not directory.is_dir():
        return
    for path in directory.iterdir():
        name = path.name
        for suffix in (".meta.json", ".csv.gz", ".json"):
            if name.endswith(suffix):
                name = name[: -len(suffix)]
                break
        else:
            continue
        if _KEY_RE.fullmatch(name):
            try:
                path.unlink()
            except OSError:
                pass
