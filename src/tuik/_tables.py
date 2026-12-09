"""Shared loaders for the v0.6 population-portal tables (JSON services and HTML tables).

Every table returned from here starts with ``year, level, province_code, province``.
Field names, labels and headers were recorded from the live portal on 2026-12-09
(see ``tests/fixtures/portal``).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any

import pandas as pd

from tuik import _cache, _fetch
from tuik._fetch import is_int
from tuik._http import BASE
from tuik._nip import FIRST_COLUMNS, Level, read_table
from tuik._text import parse_tr_float, parse_tr_int, tr_fold
from tuik._validate import _report
from tuik.errors import TuikResponseError
from tuik.provinces import canonical_from_tuik

ProvinceArg = None | str | int | Iterable[str | int]
YearArg = None | int | Iterable[int]

_SUFFIX: dict[Level, str] = {"country": "turkiye", "province": "hepsi"}
_COUNTRY = "Türkiye"


def page_url(page: str) -> str:
    """The portal page a table comes from (``source_url``)."""
    return f"{BASE}/?value={page}"


def json_rows(
    endpoint: str, page: str, level: Level, refresh: bool, form: Mapping[str, str] | None = None
) -> tuple[list[dict[str, Any]], datetime]:
    """Download (or read from cache) every row of a portal JSON service at one level.

    The country level posts ``ilAdi=TÜRKİYE``; the province level posts ``ilAdi=""``,
    which returns every province and the Türkiye rows as well.
    """
    full = {"ilAdi": "TÜRKİYE" if level == "country" else "", **(form or {})}

    def download() -> str:
        rows = _fetch._client().fetch_json_table(
            f"{BASE}/Home/{endpoint}", page, full, desc=f"TÜİK {page}"
        )
        return json.dumps(rows, ensure_ascii=False)

    def parse(payload: str) -> list[dict[str, Any]]:
        try:
            rows = json.loads(payload)
        except ValueError:
            raise TuikResponseError(f"{endpoint}: payload is not valid JSON") from None
        if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
            raise TuikResponseError(f"{endpoint}: response contains no rows")
        return rows

    return _fetch.get_parsed(json_key(endpoint, level), download, parse, refresh=refresh)


def html_table(
    name: str,
    page: str,
    value: str,
    header: list[Any],
    refresh: bool,
) -> tuple[pd.DataFrame, datetime]:
    """Download (or read from cache) one HTML table as strings, with its exact header.

    ``value`` is ``""`` (Türkiye) or ``"Hepsi"`` (all places).
    """
    return _fetch.get_parsed(
        html_key(name, value),
        lambda: _fetch._client().fetch_table(page, value, name),
        lambda html: read_table(html, header, name),
        refresh=refresh,
    )


def html_key(name: str, value: str) -> str:
    """Cache key of a portal HTML table (``value`` ``""`` or ``"Hepsi"``)."""
    return f"portal-{name.lower()}-{'hepsi' if value else 'turkiye'}"


def fresh_html(name: str, header: list[Any]) -> pd.DataFrame | None:
    """The cached Türkiye table, only if its cache entry is still fresh (no network)."""
    entry = _cache.read(html_key(name, ""))
    if entry is None or not _cache.is_fresh(entry):
        return None
    return read_table(entry.payload, header, name)


def require_level(df: pd.DataFrame, level: Level, what: str) -> None:
    """Raise if a Türkiye table lists provinces or a province table lists Türkiye."""
    wrong = df[df["level"] != level]
    if not wrong.empty:
        raise TuikResponseError(f"{what}: unexpected place {wrong['province'].iloc[0]!r}")


def check_parts_close(
    df: pd.DataFrame, parts: list[str], total: str, check: str, tolerance: int = 0
) -> None:
    """Warn on rows where ``sum(parts)`` differs from ``total`` by more than ``tolerance``."""
    off = ((df[parts].sum(axis=1) - df[total]).abs() > tolerance).to_numpy(bool)
    hit = df[off]
    _report(check, [(int(y), str(p)) for y, p in zip(hit["year"], hit["province"], strict=True)])


def numbers(cells: pd.Series, what: str, kind: str = "int") -> list[Any]:
    """Parse Turkish-formatted numbers; a malformed or negative cell raises."""
    parse = parse_tr_int if kind == "int" else parse_tr_float
    out: list[Any] = []
    for cell in cells:
        try:
            value = parse(str(cell).strip())
        except ValueError:
            raise TuikResponseError(f"{what} contains an invalid number: {cell!r}") from None
        if value < 0:
            raise TuikResponseError(f"{what} contains a negative number: {cell!r}")
        out.append(value)
    return out


def years(cells: pd.Series, what: str) -> list[int]:
    """Parse a year column."""
    out: list[int] = []
    for cell in cells:
        text = str(cell).strip()
        if not (text.isascii() and text.isdigit() and len(text) == 4):
            raise TuikResponseError(f"{what} contains an invalid year: {cell!r}")
        out.append(int(text))
    return out


def country_frame(year_cells: pd.Series, what: str) -> pd.DataFrame:
    """The four leading columns for a Türkiye-only table."""
    ys = years(year_cells, what)
    return frame(places(["TÜRKİYE"] * len(ys), None, what), ys)


def json_key(endpoint: str, level: Level) -> str:
    """Cache key of a portal JSON service at one level."""
    return f"portal-{endpoint.lower()}-{_SUFFIX[level]}"


def fresh_json(endpoint: str, level: Level) -> list[dict[str, Any]] | None:
    """The cached rows of a JSON service, only if the cache entry is still fresh.

    Used as the reference for province-total checks; never touches the network.
    """
    entry = _cache.read(json_key(endpoint, level))
    if entry is None or not _cache.is_fresh(entry):
        return None
    rows: list[dict[str, Any]] = json.loads(entry.payload)
    return rows


def fields(
    rows: list[dict[str, Any]],
    what: str,
    ints: Iterable[str] = (),
    floats: Iterable[str] = (),
    strings: Iterable[str] = (),
) -> dict[str, list[Any]]:
    """Columns of ``rows`` with their types checked; strings are stripped.

    A missing field, a wrong type or an empty string raises ``TuikResponseError``.
    """
    ints, floats, strings = list(ints), list(floats), list(strings)
    out: dict[str, list[Any]] = {k: [] for k in (*ints, *floats, *strings)}
    for r in rows:
        for k in out:
            if k not in r:
                raise TuikResponseError(f"{what}: row is missing field {k!r}")
        for k in ints:
            if not is_int(r[k]):
                raise TuikResponseError(f"{what}: field {k!r} is not an integer: {r[k]!r}")
            out[k].append(int(r[k]))
        for k in floats:
            v = r[k]
            if isinstance(v, bool) or not isinstance(v, int | float):
                raise TuikResponseError(f"{what}: field {k!r} is not a number: {v!r}")
            out[k].append(float(v))
        for k in strings:
            if not isinstance(r[k], str) or not r[k].strip():
                raise TuikResponseError(f"{what}: field {k!r} is not a non-empty string")
            out[k].append(r[k].strip())
    return out


def places(names: list[str], codes: list[int] | None, what: str) -> pd.DataFrame:
    """``level, province_code, province`` for TÜİK place names (Türkiye or a province).

    When ``codes`` is given, each must be 0 for Türkiye or the province's plate code.
    """
    seen: dict[str, tuple[Level, int | None, str]] = {}
    out: list[tuple[Level, int | None, str]] = []
    for i, raw in enumerate(names):
        if raw not in seen:
            if tr_fold(raw) == "turkiye":
                seen[raw] = ("country", None, _COUNTRY)
            else:
                code, display = canonical_from_tuik(raw)
                if code is None:
                    raise TuikResponseError(f"{what}: {raw!r} is not a current province")
                seen[raw] = ("province", code, display)
        place = seen[raw]
        if codes is not None and codes[i] != (place[1] or 0):
            raise TuikResponseError(f"{what}: province code {codes[i]} does not match {raw!r}")
        out.append(place)
    result: pd.DataFrame = pd.DataFrame(
        {
            "level": [p[0] for p in out],
            "province_code": pd.array([p[1] for p in out], dtype="Int64"),
            "province": [p[2] for p in out],
        }
    )
    return result


def labels(raw: list[str], mapping: Mapping[str, str], what: str) -> list[str]:
    """Map TÜİK category labels to codes via ``tr_fold``; an unknown label raises."""
    folded = {tr_fold(k): v for k, v in mapping.items()}
    out: list[str] = []
    for label in raw:
        key = tr_fold(" ".join(label.split()))
        if key not in folded:
            raise TuikResponseError(f"{what}: unknown category {label!r}")
        out.append(folded[key])
    return out


def check_unique_keys(df: pd.DataFrame, keys: list[str], what: str) -> None:
    """Raise on duplicate rows for ``keys`` (a broken response, not a data issue)."""
    dup = df.duplicated(keys, keep=False)
    if dup.any():
        row = df.loc[dup, keys].iloc[0].tolist()
        raise TuikResponseError(f"{what}: duplicate rows for {row!r}")


def _beyond(both: pd.DataFrame, columns: list[str], tolerance: int) -> Any:
    """Boolean mask of rows where any ``<c>_t`` and ``<c>_p`` differ by more than ``tolerance``."""
    flags = [(both[f"{c}_t"] - both[f"{c}_p"]).abs() > tolerance for c in columns]
    return pd.concat(flags, axis=1).any(axis=1).to_numpy(bool)


def check_categories_sum(
    df: pd.DataFrame,
    category: str,
    columns: list[str],
    check: str,
    total: str = "total",
    tolerance: int = 0,
) -> None:
    """Warn where the non-total categories do not add up to the ``total`` category."""
    keys = ["year", "province"]
    parts = df[df[category] != total].groupby(keys, sort=False)[columns].sum()
    totals = df[df[category] == total].set_index(keys)[columns]
    both = totals.merge(
        parts, how="inner", left_index=True, right_index=True, suffixes=("_t", "_p")
    )
    off = _beyond(both, columns, tolerance)
    bad = [(int(y), str(p)) for y, p in both.index[off]]
    _report(check, bad)


def check_provinces_match(
    provinces: pd.DataFrame,
    country: pd.DataFrame,
    keys: list[str],
    columns: list[str],
    check: str,
    tolerance: int = 0,
) -> None:
    """Warn for years where the provinces do not add up to Türkiye (per ``keys``)."""
    if country.empty or provinces.empty:
        return
    group = ["year", *keys]
    sums = provinces.groupby(group, sort=False)[columns].sum()
    tr = country.set_index(group)[columns]
    both = tr.merge(sums, how="inner", left_index=True, right_index=True, suffixes=("_t", "_p"))
    off = _beyond(both, columns, tolerance)
    years = {int(y) for y in both.index.get_level_values("year")[off]}
    _report(check, [(y, _COUNTRY) for y in sorted(years)])


def finish(
    df: pd.DataFrame,
    level: Level,
    codes: list[int] | None,
    year: YearArg,
    page: str,
    retrieved: datetime,
    sort: Iterable[str] = (),
    names: list[str] | None = None,
) -> pd.DataFrame:
    """Keep ``level`` (and ``codes``), filter years, sort and attach attrs.

    Rows are sorted by year, plate code (Türkiye first) and then ``sort``; helper
    columns whose names start with ``_`` are dropped.
    """
    df = df[df["level"] == level]
    if codes is not None:
        df = df[df["province_code"].isin(codes)]
    df = _fetch.filter_years(df, year)
    df = df.sort_values(["year", "province_code", *sort], na_position="first", kind="stable")
    df = df.drop(columns=[c for c in df.columns if str(c).startswith("_")])
    out = _fetch.attach_attrs(df.reset_index(drop=True), page_url(page), retrieved)
    out.attrs["datasets"] = list(names or [page])
    return out


def frame(places_df: pd.DataFrame, years: list[int]) -> pd.DataFrame:
    """The four leading columns from ``places`` output and years."""
    df: pd.DataFrame = pd.DataFrame({"year": pd.array(years, dtype="int64")})
    for c in FIRST_COLUMNS[1:]:
        df[c] = places_df[c].to_numpy() if c != "province_code" else places_df[c].array
    return df


def ordered(values: pd.Series, order: list[str]) -> pd.Series:
    """A sort key that puts ``values`` in ``order``."""
    rank = {v: i for i, v in enumerate(order)}
    key: pd.Series = values.map(rank)
    return key
