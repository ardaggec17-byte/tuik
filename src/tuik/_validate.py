"""Numeric consistency checks on parsed TÜİK data.

Inconsistencies in TÜİK's own data are reported with ``TuikDataWarning``;
data is never altered. Known source errors are listed and stay silent.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pandas as pd

from tuik._warn import warn
from tuik.errors import TuikDataWarning

__all__ = [
    "CHECKS",
    "KNOWN_EXCEPTIONS",
    "check_age_total",
    "check_difference",
    "check_male_female",
    "check_migration_symmetry",
    "check_non_negative_int",
    "check_parts_sum",
    "check_provinces_sum",
    "check_provinces_total",
    "check_rate_range",
    "check_unique",
]

_COUNTRY = "Türkiye"
_MAX_LISTED = 5

# (check name, year, province or "Türkiye"): known errors in TÜİK's source data.
KNOWN_EXCEPTIONS: frozenset[tuple[str, int, str]] = frozenset(
    {
        ("total_equals_male_female", 1960, "Amasya"),
        # YasBagimlilikOrani, Türkiye 1935: the age groups plus "unknown" exceed the
        # printed totals by 568 (258 male, 310 female) in TÜİK's own table.
        ("age_groups_total_total", 1935, "Türkiye"),
        ("age_groups_total_male", 1935, "Türkiye"),
        ("age_groups_total_female", 1935, "Türkiye"),
    }
)


def _report(check: str, violations: list[tuple[int, str]]) -> list[tuple[int, str]]:
    kept = sorted(v for v in violations if (check, v[0], v[1]) not in KNOWN_EXCEPTIONS)
    if kept:
        listed = ", ".join(f"{y} {label}" for y, label in kept[:_MAX_LISTED])
        extra = len(kept) - _MAX_LISTED
        if extra > 0:
            listed += f" and {extra} more"
        warn(f"TÜİK source data inconsistency ({check}): {listed}", TuikDataWarning)
    return kept


def check_male_female(df: pd.DataFrame) -> list[tuple[int, str]]:
    """Return ``(year, province)`` rows where ``total != male + female``."""
    bad = df[df["total"] != df["male"] + df["female"]]
    found = [(int(y), str(p)) for y, p in zip(bad["year"], bad["province"])]
    return _report("total_equals_male_female", found)


def check_provinces_sum(
    provinces_df: pd.DataFrame, country_df: pd.DataFrame
) -> list[tuple[int, str]]:
    """Return years where the provinces' totals do not sum to the country total."""
    sums = provinces_df.groupby("year")["total"].sum()
    country = country_df.groupby("year")["total"].sum()
    both = sums.index.intersection(country.index)
    found = [(int(y), _COUNTRY) for y in both if sums[y] != country[y]]
    return _report("provinces_sum", found)


def check_age_total(
    groups_df: pd.DataFrame, totals: dict[int, tuple[int, int, int]]
) -> list[tuple[int, str]]:
    """Return years where age-group sums differ from the TOPLAM (total, male, female)."""
    sums = groups_df.groupby("year")[["total", "male", "female"]].sum()
    by_year = {
        int(y): (int(t), int(m), int(f))
        for y, t, m, f in zip(sums.index, sums["total"], sums["male"], sums["female"], strict=True)
    }
    found: list[tuple[int, str]] = []
    for year, expected in totals.items():
        actual = by_year.get(int(year))
        if actual is not None and actual != tuple(int(v) for v in expected):
            found.append((int(year), _COUNTRY))
    return _report("age_total", found)


def check_migration_symmetry(
    raw_rows: list[dict[str, Any]], names: Mapping[int, str] | None = None
) -> list[tuple[int, str]]:
    """Check that A→B ``VerdigiGoc`` equals B→A ``AldigiGoc`` in the same year.

    Violations are labelled ``"origin→destination"`` using ``names`` (plate code
    to display name) when given, otherwise TÜİK's raw province spelling.
    """
    labels = names or {}
    index = {(int(r["Yil"]), int(r["AlanIlKodu"]), int(r["VerenIlKodu"])): r for r in raw_rows}
    found: dict[tuple[int, int, int], tuple[int, str]] = {}
    for (year, alan, veren), row in index.items():
        reverse = index.get((year, veren, alan))
        if reverse is not None and int(row["VerdigiGoc"]) == int(reverse["AldigiGoc"]):
            continue
        # report each unordered pair once, labelled from the lower-code veren
        # direction (or the only row present) so output ignores row order
        key = (year, min(alan, veren), max(alan, veren))
        canonical = row if reverse is None or veren < alan else reverse
        origin = labels.get(int(canonical["VerenIlKodu"]), canonical["VerenIlAdi"])
        destination = labels.get(int(canonical["AlanIlKodu"]), canonical["AlanIlAdi"])
        found[key] = (year, f"{origin}→{destination}")
    return _report("migration_symmetry", list(found.values()))


def check_parts_sum(
    df: pd.DataFrame, parts: list[str], total: str, check: str
) -> list[tuple[int, str]]:
    """Return ``(year, province)`` rows where ``sum(parts) != total``.

    Rows with a missing value in any involved column are skipped.
    """
    columns = [*parts, total]
    complete = df[columns].notna().all(axis=1)
    sub = df[complete]
    bad = sub[parts].sum(axis=1) != sub[total]
    hit = sub[bad]
    found = [(int(y), str(p)) for y, p in zip(hit["year"], hit["province"], strict=True)]
    return _report(check, found)


def check_difference(
    df: pd.DataFrame, a: str, b: str, result: str, check: str
) -> list[tuple[int, str]]:
    """Return ``(year, province)`` rows where ``a - b != result``.

    Rows with a missing value in any involved column are skipped.
    """
    sub = df[df[[a, b, result]].notna().all(axis=1)]
    hit = sub[sub[a] - sub[b] != sub[result]]
    found = [(int(y), str(p)) for y, p in zip(hit["year"], hit["province"], strict=True)]
    return _report(check, found)


def check_provinces_total(
    provinces_df: pd.DataFrame, country_df: pd.DataFrame, column: str, check: str
) -> list[tuple[int, str]]:
    """Return years where the provinces' ``column`` does not sum to the country value.

    A year is verified only if every province value and the country value are
    present; years with any missing value, or absent from either frame, are
    skipped silently.
    """
    known = provinces_df.groupby("year")[column].agg(lambda v: bool(v.notna().all()))
    sums = provinces_df.groupby("year")[column].sum()
    country_ok = country_df.groupby("year")[column].agg(lambda v: bool(v.notna().all()))
    country = country_df.groupby("year")[column].sum()
    both = sums.index.intersection(country.index)
    found = [
        (int(y), _COUNTRY) for y in both if known[y] and country_ok[y] and sums[y] != country[y]
    ]
    return _report(check, found)


def _labels(rows: pd.DataFrame) -> list[tuple[int, str]]:
    places = rows["province"] if "province" in rows.columns else [_COUNTRY] * len(rows)
    return [(int(y), str(p)) for y, p in zip(rows["year"], places)]


def check_rate_range(
    df: pd.DataFrame, col: str, lo: float = 0.0, hi: float = 100.0
) -> list[tuple[int, str]]:
    """Return rows whose ``col`` is outside ``[lo, hi]`` (missing values are skipped)."""
    values = df[col]
    bad = df[(values.notna() & ((values < lo) | (values > hi))).fillna(False).to_numpy(bool)]
    return _report(f"rate_range_{col}", _labels(bad))


def check_non_negative_int(df: pd.DataFrame, col: str) -> list[tuple[int, str]]:
    """Return rows whose ``col`` is negative or not a whole number (missing skipped)."""
    values = df[col].astype("Float64")
    wrong = values.notna() & ((values < 0) | (values != values.round()))
    bad = df[wrong.fillna(False).to_numpy(bool)]
    return _report(f"non_negative_int_{col}", _labels(bad))


def check_unique(df: pd.DataFrame, keys: list[str]) -> list[tuple[int, str]]:
    """Return the rows whose ``keys`` occur more than once."""
    bad = df[df.duplicated(keys, keep="first")]
    return _report("unique", _labels(bad))


CHECKS: Mapping[str, Any] = {
    "male_female": check_male_female,
    "provinces_sum": check_provinces_sum,
    "provinces_total": check_provinces_total,
    "parts_sum": check_parts_sum,
    "difference": check_difference,
    "age_total": check_age_total,
    "rate_range": check_rate_range,
    "non_negative_int": check_non_negative_int,
    "unique": check_unique,
}
"""Ready-made checks to pick from when a dataset joins the catalog.

Month continuity lives in ``tuik.economy._check_contiguous`` (it would import in a cycle here).
"""
