"""Turn parsed SDMX series and their structure into one tidy, labelled table."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from tuik._sdmx import Obs
from tuik._sdmx_struct import Dimension, Structure
from tuik._text import tr_fold

_RESERVED = {"period", "date", "is_total", "value", "status"}
_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_QUARTER_MONTH = {"Q1": 1, "Q2": 4, "Q3": 7, "Q4": 10, "S1": 1, "S2": 7}


def _period_date(period: str) -> pd.Timestamp | None:
    year, _, rest = period.partition("-")
    if not rest:
        return pd.Timestamp(int(year), 1, 1)
    if rest.isdigit():
        return pd.Timestamp(int(year), int(rest), 1)
    month = _QUARTER_MONTH.get(rest)
    return pd.Timestamp(int(year), month, 1) if month else None


def _column_names(dims: list[Dimension]) -> list[str]:
    used = set(_RESERVED)
    out = []
    for dim in dims:
        base = _NON_ALNUM.sub("_", tr_fold(dim.name_tr)).strip("_") or dim.id.lower()
        name, n = base, 1
        while name in used or f"{name}_code" in used:
            n += 1
            name = f"{base}_{n}"
        used.update((name, f"{name}_code"))
        out.append(name)
    return out


def _totals(dim: Dimension, codes: pd.Series) -> pd.Series:
    """True where ``codes`` (one dimension) is a total of other codes in the table."""
    present = set(codes.unique())
    total = {"_T"}
    total.update(dim.parents[c] for c in present if c in dim.parents)
    if dim.id == "REF_AREA" and any(c.startswith("TR") and len(c) > 2 for c in present):
        total.add("TR")
    return codes.isin(total & present)


def tidy(series: list[tuple[dict[str, str], list[Obs]]], struct: Structure) -> pd.DataFrame:
    """One row per observation: period, date, a label and code column per dimension
    that varies, ``is_total``, ``value`` and ``status``.

    Dimensions with one code in the whole table are left out and recorded in
    ``df.attrs["constant"]`` as ``{column: label}``.
    """
    known = {d.id for d in struct.dimensions}
    extra = sorted({k for key, _ in series for k in key} - known)
    dims = list(struct.dimensions) + [Dimension(k, k) for k in extra]
    names = _column_names(dims)

    codes: dict[str, list[str]] = {d.id: [] for d in dims}
    periods: list[str] = []
    values: list[float] = []
    status_codes: list[str] = []
    for key, obs in series:
        n = len(obs)
        for d in dims:
            codes[d.id].extend([key.get(d.id, "")] * n)
        for period, value, attrs in obs:
            periods.append(period)
            values.append(value)
            status_codes.append(attrs.get("OBS_STATUS", ""))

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
        labels = code_s.map(dim.labels).where(lambda s: s.notna(), code_s)
        if code_s.nunique() <= 1:
            if len(code_s):
                constant[name] = str(labels.iloc[0])
            continue
        out[name] = labels.astype(object)
        out[f"{name}_code"] = code_s
        is_total |= _totals(dim, code_s).to_numpy()
    status_labels = struct.attributes.get("OBS_STATUS", {})
    out["is_total"] = pd.Series(is_total, dtype=bool)
    out["value"] = pd.Series(values, dtype="float64")
    out["status"] = pd.Series([status_labels.get(c, c) for c in status_codes], dtype=object)
    df = pd.DataFrame(out)
    sort_by = [c for c in df.columns if c.endswith("_code")] + ["date", "period"]
    df = df.sort_values(sort_by, kind="stable", na_position="last").reset_index(drop=True)
    df.attrs["constant"] = constant
    return df
