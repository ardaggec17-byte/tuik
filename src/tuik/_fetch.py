"""Cached fetching, result attributes and year filtering."""

from __future__ import annotations

import numbers
import warnings
from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from typing import TypeVar

import pandas as pd

from tuik import _cache
from tuik._http import NipClient
from tuik._version import __version__
from tuik.errors import TuikConnectionError

_SOURCE = "TÜİK – Nüfus İstatistikleri Portalı"
_CLIENT: NipClient | None = None
_T = TypeVar("_T")


def _client() -> NipClient:
    """Lazily created shared HTTP client."""
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = NipClient()
    return _CLIENT


def get_raw(
    key: str,
    download: Callable[[], str],
    refresh: bool = False,
    validate: Callable[[str], object] | None = None,
) -> tuple[str, datetime]:
    """Return ``(payload, retrieved_at)``, using the cache when fresh.

    If the download fails with a connection error and any cached copy exists,
    that copy is returned with a warning. Response-format errors always propagate.
    A freshly downloaded payload is passed to ``validate`` before it is cached;
    if ``validate`` raises, nothing is written and any existing entry is kept.
    """
    entry = _cache.read(key)
    if entry is not None and not refresh and _cache.is_fresh(entry):
        return entry.payload, entry.retrieved_at
    try:
        payload = download()
    except TuikConnectionError:
        if entry is None:
            raise
        warnings.warn(
            f"Could not reach TÜİK; using cached data from {entry.retrieved_at.date().isoformat()}",
            UserWarning,
            stacklevel=2,
        )
        return entry.payload, entry.retrieved_at
    if validate is not None:
        validate(payload)
    retrieved_at = datetime.now(timezone.utc)
    try:
        _cache.write(key, payload, retrieved_at)
    except (OSError, ValueError) as exc:
        warnings.warn(f"could not write cache: {exc}", UserWarning, stacklevel=2)
    return payload, retrieved_at


def get_parsed(
    key: str,
    download: Callable[[], str],
    parse: Callable[[str], _T],
    refresh: bool = False,
) -> tuple[_T, datetime]:
    """Like :func:`get_raw`, but return ``parse(payload)``.

    A fresh download is parsed before it is cached (so an unparsable response is
    never cached) and that result is reused; a cached payload is parsed once here.
    """
    parsed: list[_T] = []

    def validate(payload: str) -> None:
        parsed.append(parse(payload))

    payload, retrieved_at = get_raw(key, download, refresh=refresh, validate=validate)
    return (parsed[0] if parsed else parse(payload)), retrieved_at


def attach_attrs(df: pd.DataFrame, source_url: str, retrieved_at: datetime) -> pd.DataFrame:
    """Record provenance on ``df.attrs`` and return the same frame."""
    df.attrs["source"] = _SOURCE
    df.attrs["source_url"] = source_url
    df.attrs["retrieved_at"] = retrieved_at.isoformat()
    df.attrs["tuik_version"] = __version__
    return df


def is_int(x: object) -> bool:
    """True for Python and NumPy integers, False for ``bool``."""
    return isinstance(x, numbers.Integral) and not isinstance(x, bool)


def filter_years(df: pd.DataFrame, year: None | int | Iterable[int]) -> pd.DataFrame:
    """Keep rows whose ``year`` is requested; ``None`` returns ``df`` unchanged."""
    if year is None:
        return df
    wanted: set[int]
    req: object
    if is_int(year):
        req = int(year)  # type: ignore[arg-type]
        wanted = {req}
    elif isinstance(year, (bool, str, bytes)) or not isinstance(year, Iterable):
        raise TypeError("year must be an int, an iterable of ints, or None")
    else:
        items = list(year)
        if not all(is_int(i) for i in items):
            raise TypeError("year must contain only ints")
        wanted = {int(i) for i in items}
        req = sorted(wanted)
    out = df[df["year"].isin(wanted)]
    if out.empty:
        available = sorted(int(y) for y in df["year"].unique())
        raise ValueError(f"No data for year(s) {req}. Available years: {available}")
    return out.reset_index(drop=True)
