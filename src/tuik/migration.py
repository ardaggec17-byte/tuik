"""Province-to-province migration flows."""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any, Literal

import pandas as pd

from tuik import _fetch
from tuik._entry import data_function
from tuik._fetch import collects_stale
from tuik._http import MIGRATION_PAGE
from tuik._validate import check_migration_symmetry
from tuik.errors import TuikResponseError
from tuik.provinces import canonical_from_tuik, resolve_provinces

_INT_KEYS = ("Yil", "AlanIlKodu", "VerenIlKodu", "AldigiGoc")
_STR_KEYS = ("AlanIlAdi", "VerenIlAdi")
_COLUMNS = ["year", "origin_code", "origin", "destination_code", "destination", "migrants"]


def _is_int(x: object) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _canonical(name: str, code: int) -> str:
    canon_code, display = canonical_from_tuik(name)
    if canon_code != code:
        raise TuikResponseError(
            f"Province code {code} does not match name {name!r} in TÜİK response"
        )
    return display


def _parse(rows: list[dict[str, Any]]) -> pd.DataFrame:
    if not isinstance(rows, list) or not rows:
        raise TuikResponseError("Migration response contains no rows")
    records = []
    for r in rows:
        for k in (*_INT_KEYS, *_STR_KEYS, "VerdigiGoc"):
            if not isinstance(r, dict) or k not in r:
                raise TuikResponseError(f"Migration row is missing field {k!r}")
        for k in (*_INT_KEYS, "VerdigiGoc"):
            if not _is_int(r[k]):
                raise TuikResponseError(f"Migration field {k!r} is not an integer: {r[k]!r}")
        for k in _STR_KEYS:
            if not isinstance(r[k], str):
                raise TuikResponseError(f"Migration field {k!r} is not a string: {r[k]!r}")
        records.append(
            (
                r["Yil"],
                r["VerenIlKodu"],
                _canonical(r["VerenIlAdi"], r["VerenIlKodu"]),
                r["AlanIlKodu"],
                _canonical(r["AlanIlAdi"], r["AlanIlKodu"]),
                r["AldigiGoc"],
            )
        )
    df: pd.DataFrame = pd.DataFrame.from_records(records, columns=_COLUMNS)
    for c in ("year", "origin_code", "destination_code", "migrants"):
        df[c] = df[c].astype("int64")
    _check_complete(df)
    return df


def _check_complete(df: pd.DataFrame) -> None:
    """Require exactly one row per ordered pair of distinct provinces in each year."""
    self_pairs = df[df["origin_code"] == df["destination_code"]]
    if not self_pairs.empty:
        r = self_pairs.iloc[0]
        raise TuikResponseError(
            f"Migration response has a row with the same province as origin and destination "
            f"({int(r['year'])}, {r['origin']})"
        )
    dup = df.duplicated(["year", "origin_code", "destination_code"], keep=False)
    if dup.any():
        r = df[dup].iloc[0]
        raise TuikResponseError(
            f"Migration response has duplicate rows for {int(r['year'])} "
            f"{r['origin']}→{r['destination']}"
        )
    for year in sorted(set(df["year"].tolist())):
        group = df[df["year"] == year]
        n = len(set(group["origin_code"]) | set(group["destination_code"]))
        expected = n * (n - 1)
        if len(group) != expected:
            raise TuikResponseError(
                f"Migration response for {year} has {len(group)} rows; "
                f"expected {expected} (every ordered pair of {n} provinces)"
            )


def _load(payload: str) -> tuple[list[dict[str, Any]], pd.DataFrame]:
    try:
        rows = json.loads(payload)
    except ValueError:
        raise TuikResponseError("Migration payload is not valid JSON") from None
    return rows, _parse(rows)


@data_function("annual", "2008 – 2025")
@collects_stale
def migration(
    year: None | int | Iterable[int] = None,
    origin: None | str | int | Iterable[str | int] = None,
    destination: None | str | int | Iterable[str | int] = None,
    format: Literal["long", "matrix"] = "long",
    refresh: bool = False,
) -> pd.DataFrame:
    """Directed province-to-province migration counts.

    ``format="long"`` returns one row per year and ordered province pair;
    ``format="matrix"`` requires a single ``int`` year and returns an
    origin x destination matrix (diagonal 0).
    """
    if format not in ("long", "matrix"):
        raise ValueError("format must be 'long' or 'matrix'")
    if format == "matrix" and not _fetch.is_int(year):
        raise ValueError("format='matrix' requires a single year (an int)")
    origins = resolve_provinces(origin)
    destinations = resolve_provinces(destination)

    (rows, df), retrieved_at = _fetch.get_parsed(
        "migration",
        lambda: json.dumps(_fetch._client().fetch_migration(), ensure_ascii=False),
        _load,
        refresh=refresh,
    )
    names = dict(zip(df["origin_code"].tolist(), df["origin"].tolist()))
    names.update(zip(df["destination_code"].tolist(), df["destination"].tolist()))
    check_migration_symmetry(rows, names)

    df = _fetch.filter_years(df, year)
    if format == "matrix":
        return _fetch.attach_attrs(
            _to_matrix(df, origins, destinations), MIGRATION_PAGE, retrieved_at
        )
    if origins is not None:
        df = df[df["origin_code"].isin(origins)]
    if destinations is not None:
        df = df[df["destination_code"].isin(destinations)]
    df = df.sort_values(["year", "origin_code", "destination_code"]).reset_index(drop=True)
    return _fetch.attach_attrs(df, MIGRATION_PAGE, retrieved_at)


def _to_matrix(
    df: pd.DataFrame, origins: list[int] | None, destinations: list[int] | None
) -> pd.DataFrame:
    names = (
        pd.concat(
            [
                df[["origin_code", "origin"]].set_axis(["code", "name"], axis=1),
                df[["destination_code", "destination"]].set_axis(["code", "name"], axis=1),
            ]
        )
        .drop_duplicates("code")
        .sort_values("code")
    )
    order = names["name"].tolist()
    rows = names[names["code"].isin(origins)]["name"].tolist() if origins is not None else order
    cols = (
        names[names["code"].isin(destinations)]["name"].tolist()
        if destinations is not None
        else order
    )
    # pivot (not pivot_table) raises on duplicate keys instead of summing them
    m: pd.DataFrame = df.pivot(index="origin", columns="destination", values="migrants")
    m = m.reindex(index=rows, columns=cols).fillna(0).astype("int64")
    for n in rows:
        if n in m.columns:
            m.loc[n, n] = 0
    m.index.name = "origin"
    m.columns.name = "destination"
    return m
