"""Turn parsed SDMX series and their structure into one tidy, labelled table."""

from __future__ import annotations

import math
import re
from collections import Counter

import numpy as np
import pandas as pd

from tuik._sdmx import Obs
from tuik._sdmx_struct import Dimension, Structure
from tuik._text import tr_fold
from tuik._warn import warn
from tuik.errors import TuikDataWarning

_RESERVED = {"period", "date", "is_total", "value", "status"}
_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_QUARTER_MONTH = {"Q1": 1, "Q2": 4, "Q3": 7, "Q4": 10, "S1": 1, "S2": 7}
_MAX_LISTED = 5
# TÜİK's names for the attribute that says whether a value is confidential ("C").
_CONFIDENTIALITY = ("CONF_STATUS", "CONF", "GIZLILIK", "GIZLILIK_DURUMU")
# Statuses that do not say why a value is empty: none, "normal", "provisional".
_NO_REASON = {"", "A", "P"}
_MAX_DECIMALS = 6


def _period_date(period: str) -> pd.Timestamp | None:
    year, _, rest = period.partition("-")
    if not rest:
        return pd.Timestamp(int(year), 1, 1)
    if rest.isdigit():
        return pd.Timestamp(int(year), int(rest), 1)
    month = _QUARTER_MONTH.get(rest)
    return pd.Timestamp(int(year), month, 1) if month else None


def period_kind(period: str) -> str:
    """Annual, quarterly, half-yearly or monthly, told by how the period is written."""
    _, _, rest = period.partition("-")
    return "annual" if not rest else "monthly" if rest.isdigit() else rest[0]


def column_names(dims: list[Dimension], lang: str = "tr") -> list[str]:
    """Column name of each dimension: its name in ``lang``, folded to snake case."""
    used = set(_RESERVED)
    out = []
    for dim in dims:
        base = _NON_ALNUM.sub("_", tr_fold(dim.name(lang))).strip("_")
        while base.endswith("_code"):  # "Activity Code": "_code" marks code columns
            base = base.removesuffix("_code")
        base = base or dim.id.lower()
        name, n = base, 1
        while name in used or f"{name}_code" in used:
            n += 1
            name = f"{base}_{n}"
        used.update((name, f"{name}_code"))
        out.append(name)
    return out


def total_codes(dim: Dimension, present: set[str]) -> set[str]:
    """The codes of ``dim`` in ``present`` that are totals of other codes there."""
    total = {"_T"}
    total.update(dim.parents[c] for c in present if c in dim.parents)
    if dim.id == "REF_AREA" and any(c.startswith("TR") and len(c) > 2 for c in present):
        total.add("TR")
    return total & present


def _totals(dim: Dimension, codes: pd.Series) -> pd.Series:
    """True where ``codes`` (one dimension) is a total of other codes in the table."""
    return codes.isin(total_codes(dim, set(codes.unique())))


def _status_labels(struct: Structure, attribute: str, lang: str) -> dict[str, str]:
    labels = dict(struct.attributes.get(attribute, {}))
    if lang == "en":
        labels.update({k: v for k, v in struct.attributes_en.get(attribute, {}).items() if v})
    return labels


def tidy(
    series: list[tuple[dict[str, str], list[Obs]]], struct: Structure, lang: str = "tr"
) -> pd.DataFrame:
    """One row per observation: period, date, a label and code column per dimension
    that varies, ``is_total``, ``value`` and ``status``. ``lang="en"`` uses TÜİK's
    English names and labels where it has them, Turkish where not.

    A confidential value is published empty, often marked "normal" or not at all; its
    ``status`` is TÜİK's label for confidential.

    Dimensions with one code in the whole table are left out and recorded in
    ``df.attrs["constant"]`` as ``{column: label}``.
    """
    known = {d.id for d in struct.dimensions}
    extra = sorted({k for key, _ in series for k in key} - known)
    dims = list(struct.dimensions) + [Dimension(k, k) for k in extra]
    names = column_names(dims, lang)

    codes: dict[str, list[str]] = {d.id: [] for d in dims}
    periods: list[str] = []
    values: list[float] = []
    statuses: list[str] = []
    status_labels = _status_labels(struct, "OBS_STATUS", lang)
    confidential = {a: _status_labels(struct, a, lang).get("C", "C") for a in _CONFIDENTIALITY}
    for key, obs in series:
        n = len(obs)
        for d in dims:
            codes[d.id].extend([key.get(d.id, "")] * n)
        for period, value, attrs in obs:
            periods.append(period)
            values.append(value)
            code = attrs.get("OBS_STATUS", "")
            status = status_labels.get(code, code)
            if math.isnan(value) and code in _NO_REASON:
                status = next(
                    (confidential[a] for a in _CONFIDENTIALITY if attrs.get(a) == "C"), status
                )
            statuses.append(status)

    period_s = pd.Series(periods, dtype=object)
    dates = {p: _period_date(p) for p in set(periods)}
    out: dict[str, object] = {
        "period": period_s,
        "date": pd.to_datetime(period_s.map(dates)).astype("datetime64[ns]"),
    }
    constant: dict[str, str] = {}
    is_total = np.zeros(len(periods), dtype=bool)
    for dim, name in zip(dims, names):
        code_s = pd.Series(codes[dim.id], dtype=object)
        labels = code_s.map({c: dim.label(c, lang) for c in code_s.unique()})
        if code_s.nunique() <= 1:
            if len(code_s):
                constant[name] = str(labels.iloc[0])
            continue
        out[name] = labels.astype(object)
        out[f"{name}_code"] = code_s
        is_total |= _totals(dim, code_s).to_numpy()
    out["is_total"] = pd.Series(is_total, dtype=bool)
    out["value"] = pd.Series(values, dtype="float64")
    out["status"] = pd.Series(statuses, dtype=object)
    df = pd.DataFrame(out)
    sort_by = [c for c in df.columns if c.endswith("_code")] + ["date", "period"]
    df = df.sort_values(sort_by, kind="stable", na_position="last").reset_index(drop=True)
    df.attrs["constant"] = constant
    return df


def _decimals(values: pd.Series) -> pd.Series:
    """Decimal places each value was rounded to; ``_MAX_DECIMALS + 1`` if more."""
    out = pd.Series(_MAX_DECIMALS + 1, index=values.index, dtype="int64")
    for d in range(_MAX_DECIMALS, -1, -1):
        rounded = (values - values.round(d)).abs() <= 1e-9 * values.abs().clip(lower=1)
        out = out.mask(rounded, d)
    return out


def _nearest_total(
    code: str, parents: dict[str, str], present: set[str], root: str | None
) -> str | None:
    """The closest ancestor of ``code`` that is in the table, else ``root``."""
    seen: set[str] = set()
    parent = parents.get(code)
    while parent and parent not in seen:
        if parent in present:
            return parent
        seen.add(parent)
        parent = parents.get(parent)
    return root


def total_mismatches(df: pd.DataFrame, dim: Dimension, name: str) -> pd.DataFrame | None:
    """Total rows that differ from the sum of their parts in dimension ``dim``.

    Returns the code columns, ``period``, the total's label (in ``name``), ``value``
    and ``parts_sum``; None when nothing differs or the dimension cannot be judged.
    """
    col = f"{name}_code"
    present = set(df[col].unique())
    root = "_T" if "_T" in present else None
    if root is None and dim.id == "REF_AREA" and "TR" in present:
        root = "TR"
    part_of = {c: _nearest_total(c, dim.parents, present, root) for c in present if c != root}
    totals = {p for p in part_of.values() if p is not None}
    part_of = {c: p for c, p in part_of.items() if p is not None}
    if not totals:
        return None
    others = [c for c in df.columns if c.endswith("_code") and c != col]
    keys = [*others, "period", "_total"]
    parts = df.loc[df[col].isin(part_of), [*others, "period", col, name, "value"]]
    # Contra accounts ("Reeskontu (-)") are published positive and subtracted;
    # told by the Turkish label, whatever language the table is in.
    contra = {c for c in part_of if dim.label(c).rstrip().endswith("(-)")}
    minus = parts[col].isin(contra)
    parts = parts.assign(
        _total=parts[col].map(part_of),
        _decimals=_decimals(parts["value"]),
        _signed=parts["value"].where(~minus, -parts["value"]),
    )
    sums = parts.groupby(keys, dropna=False).agg(
        parts_sum=("_signed", "sum"),
        parts_n=("value", "size"),
        parts_valued=("value", "count"),
        parts_decimals=("_decimals", "max"),
    )
    tot = df.loc[df[col].isin(totals), [*others, "period", col, "value", name]]
    tot = tot.rename(columns={col: "_total"}).set_index(keys)
    j = sums.join(tot, how="inner").reset_index()
    family = [*others, "_total"]
    # Only periods with every part of the series present and published (two or
    # more), and a published total.
    full = j.groupby(family, dropna=False)["parts_n"].transform("max")
    j = j[(j.parts_n >= 2) & (j.parts_n == full) & (j.parts_valued == j.parts_n)]
    j = j[j["value"].notna()]
    if j.empty:
        return None
    diff = (j.parts_sum - j["value"]).abs()
    # Published figures are rounded: allow half a unit of the last published
    # decimal per part (none for unrounded values), or 0.1%.
    decimals = np.maximum(j.parts_decimals, _decimals(j["value"]))
    unit = np.where(decimals <= _MAX_DECIMALS, 10.0**-decimals, 0.0)
    tolerance = np.maximum(0.5 * j.parts_n * unit, 0.001 * j["value"].abs())
    j = j.assign(ok=diff <= tolerance, evidence=(diff <= tolerance) & (j["value"] != 0))
    # A series of totals is additive when its parts add up, with non-zero totals,
    # in at least two periods and 90% of all; index and rate tables stay silent.
    stats = j.groupby(family, dropna=False).agg(
        evidence=("evidence", "sum"), ok=("ok", "sum"), n=("ok", "size")
    )
    additive = stats[(stats.evidence >= 2) & (stats.ok >= 0.9 * stats.n)].index
    bad = j[~j.ok & j.set_index(family).index.isin(additive)]
    if bad.empty:
        return None
    bad = bad.rename(columns={"_total": col})
    out: pd.DataFrame = bad[[*others, col, "period", name, "value", "parts_sum"]]
    return out


def check_totals(df: pd.DataFrame, struct: Structure, lang: str = "tr") -> list[str]:
    """Warn where a total row differs from the sum of its parts.

    Each dimension with totals (``_T``, a parent code, or Türkiye next to its
    regions) is checked within every combination of the other dimensions; only
    series whose parts add up in most periods are judged, so index and rate
    tables are left alone. Returns the ``"<period> <total label>"`` found.
    """
    found: list[str] = []
    for dim, name in zip(struct.dimensions, column_names(list(struct.dimensions), lang)):
        if f"{name}_code" not in df.columns:
            continue
        rows = total_mismatches(df, dim, name)
        if rows is not None:
            bad = [f"{p} {label}" for p, label in zip(rows["period"], rows[name])]
            counts = Counter(bad)
            entries = [f"{k} ({n} series)" if n > 1 else k for k, n in counts.items()]
            listed = ", ".join(entries[:_MAX_LISTED])
            if len(entries) > _MAX_LISTED:
                listed += f" and {len(entries) - _MAX_LISTED} more"
            warn(
                f"TÜİK source data inconsistency (total differs from the sum of its parts, "
                f"{name}): {listed}",
                TuikDataWarning,
            )
            found.extend(bad)
    return found
