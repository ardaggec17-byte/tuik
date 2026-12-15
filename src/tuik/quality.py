"""``tuik.quality()``: what is missing or inconsistent in one of TÜİK's SDMX tables."""

from __future__ import annotations

import warnings
from collections.abc import Mapping

import numpy as np
import pandas as pd

from tuik._fetch import collects_stale
from tuik._range import RangeArg
from tuik._sdmx_catalog import flow
from tuik._sdmx_struct import Structure, structure
from tuik._sdmx_tidy import column_names, period_kind, total_mismatches
from tuik.errors import TuikDataWarning
from tuik.registry import get

COLUMNS = ["check", "period", "series", "value", "expected", "detail"]
CHECKS = {
    "total": "totals that differ from the sum of their parts",
    "missing": "observations published without a value",
    "gap": "periods a series skips while others have them",
    "ends_early": "series that stop before the table's last period",
}


_SPARSE = 0.05
_MANY = 50


def _series_names(df: pd.DataFrame, keys: list[str]) -> pd.Series:
    """``"cinsiyet=Erkek, yas=15-24"`` for every row, from the label columns."""
    out = pd.Series("", index=df.index, dtype=object)
    for i, key in enumerate(keys):
        name = key.removesuffix("_code")
        out = out + (", " if i else "") + name + "=" + df[name].astype(str)
    return out


def _frame(rows: pd.DataFrame, check: str) -> pd.DataFrame:
    return rows.assign(check=check).reindex(columns=COLUMNS)


def _continuity(df: pd.DataFrame, keys: list[str]) -> list[pd.DataFrame]:
    """Gaps inside series, and series that end before the table does.

    In a table where more than ``_SPARSE`` of the cells (and ``_MANY``) are left out, TÜİK does not
    publish empty combinations: that is one finding, not one per cell.
    """
    kinds = df["period"].map({p: period_kind(p) for p in df["period"].unique()})
    number = pd.Series(0, index=df.index)
    if keys:
        number = df.groupby(keys, sort=False, dropna=False).ngroup()
    found: list[pd.DataFrame] = []
    for _, part in df.assign(_number=number).groupby(kinds, sort=True):
        valued = part[part["value"].notna()]
        order = list(valued.drop_duplicates("period").sort_values(["date", "period"])["period"])
        rank = {p: i for i, p in enumerate(order)}
        spans = valued["period"].map(rank).groupby(valued["_number"]).agg(["min", "max"])
        if spans.empty:
            continue
        names = part.drop_duplicates("_number").set_index("_number")["_series"]
        # rows there, with or without a value, between a series' first and last value
        at = part["period"].map(rank)
        first, last = part["_number"].map(spans["min"]), part["_number"].map(spans["max"])
        inside = part[(at >= first) & (at <= last)]
        there = inside.groupby("_number")["period"].nunique()
        lacking = (spans["max"] - spans["min"] + 1) - there
        lacking = lacking[lacking > 0].astype(int)
        n_gaps = int(lacking.to_numpy().sum())
        ended = spans[spans["max"] < len(order) - 1]
        if n_gaps > max(_MANY, _SPARSE * (n_gaps + len(inside))):
            detail = (
                f"{n_gaps} of {n_gaps + len(inside)} combinations are left out, "
                f"probably zeros or too few to publish"
            )
            some = f"{len(lacking)} of {len(spans)} series"
            found.append(_frame(pd.DataFrame({"series": [some], "detail": [detail]}), "gap"))
            continue
        bounds = dict(zip(spans.index, zip(spans["min"].tolist(), spans["max"].tolist())))
        gaps = []
        holes = inside[inside["_number"].isin(lacking.index)].groupby("_number")["period"]
        for n, periods in holes:
            lo, hi = bounds[n]
            have = set(periods)
            gaps += [(p, names.at[n]) for p in order[lo:hi] if p not in have]
        found.append(_frame(pd.DataFrame(gaps, columns=["period", "series"]), "gap"))
        ends = pd.DataFrame(
            {
                "period": [order[int(i)] for i in ended["max"]],
                "series": names.reindex(ended.index).to_numpy(),
                "detail": f"the table goes on to {order[-1]}",
            }
        )
        found.append(_frame(ends, "ends_early"))
    return found


def findings(df: pd.DataFrame, struct: Structure, lang: str = "tr") -> pd.DataFrame:
    """Every finding of the checks in ``CHECKS`` on a tidy SDMX table, one per row."""
    keys = [c for c in df.columns if c.endswith("_code")]
    df = df.assign(_series=_series_names(df, keys))
    found: list[pd.DataFrame] = []
    dims = list(struct.dimensions)
    for dim, name in zip(dims, column_names(dims, lang)):
        bad = total_mismatches(df, dim, name) if f"{name}_code" in df.columns else None
        if bad is None:
            continue
        labels = df.drop_duplicates(keys).set_index(keys)["_series"]
        diff = bad["value"] - bad["parts_sum"]
        share = (diff / bad["value"].where(bad["value"] != 0)).abs() * 100
        bad = bad.assign(
            series=labels.reindex(pd.MultiIndex.from_frame(bad[keys])).to_numpy()
            if len(keys) > 1
            else labels.reindex(bad[keys[0]]).to_numpy(),
            expected=bad["parts_sum"],
            detail=[
                f"differs from the sum of its parts by {d:.10g}"
                + (f" ({s:.1f}%)" if np.isfinite(s) else "")
                for d, s in zip(diff, share)
            ],
        )
        found.append(_frame(bad, "total"))
    empty = df[df["value"].isna()]
    found.append(
        _frame(
            empty[["period"]].assign(
                series=empty["_series"], detail=empty["status"].replace("", "no status given")
            ),
            "missing",
        )
    )
    found += _continuity(df, keys)
    found = [f for f in found if len(f)]
    if not found:
        return pd.DataFrame(columns=COLUMNS).astype({"value": "float64", "expected": "float64"})
    out = pd.concat([f.astype({"value": "float64", "expected": "float64"}) for f in found])
    return out.reset_index(drop=True)


@collects_stale
def quality(
    dataflow: str,
    *,
    filters: Mapping[str, object] | None = None,
    lang: str = "tr",
    start: RangeArg = None,
    end: RangeArg = None,
    progress: bool = True,
    refresh: bool = False,
) -> pd.DataFrame:
    """Report what is missing or inconsistent in one of TÜİK's SDMX tables.

    Returns one row per finding: ``check``, ``period``, ``series`` (the breakdowns it
    is about), ``value``, ``expected`` and ``detail``. The checks are ``"total"`` (a
    total differs from the sum of its parts, which is in ``expected``), ``"missing"``
    (published without a value; ``detail`` has TÜİK's status), ``"gap"`` (a series skips
    a period that others have) and ``"ends_early"`` (a series stops before the table
    does). ``attrs["summary"]`` has the counts; a short version is printed.

    A finding is something to look at, not always an error: TÜİK hides confidential
    values and ends old series on purpose. Where it leaves out many combinations (zeros in
    detailed counts), ``"gap"`` is one row for the table. The table is downloaded like
    ``tuik.get(dataflow, ...)``, or taken from the cache.
    """
    row = flow(dataflow)
    with warnings.catch_warnings():
        # the report lists these one by one
        warnings.filterwarnings("ignore", "TÜİK source data inconsistency", TuikDataWarning)
        df = get(
            str(row["id"]),
            filters=filters,
            lang=lang,
            progress=progress,
            refresh=refresh,
            start=start,
            end=end,
        )
    struct = structure(str(row["dsd"]), str(row["dsd_version"]))
    report = findings(df, struct, lang)
    keys = [c for c in df.columns if c.endswith("_code")]
    counts = report["check"].value_counts()
    statuses = df.loc[df["status"] != "", "status"].value_counts()
    by_date = df.sort_values(["date", "period"])["period"]
    report.attrs = {k: v for k, v in df.attrs.items() if k != "constant"}
    report.attrs["summary"] = {
        "rows": len(df),
        "series": len(df[keys].drop_duplicates()) if keys else min(len(df), 1),
        "periods": (str(by_date.iloc[0]), str(by_date.iloc[-1])) if len(df) else None,
        "missing_share": float(df["value"].isna().mean()) if len(df) else 0.0,
        "statuses": {str(k): int(v) for k, v in statuses.items()},
        "checks": {c: int(counts.get(c, 0)) for c in CHECKS},
    }
    print(_text(str(row["id"]), report))
    return report


def _text(flow_id: str, report: pd.DataFrame) -> str:
    info = report.attrs["summary"]
    title = report.attrs["title_tr"] or report.attrs["title_en"]
    lines = [f"{flow_id} — {title}"]
    if info["periods"] is None:
        return lines[0] + "\n  no rows"
    first, last = info["periods"]
    lines.append(f"  {info['rows']} rows, {info['series']} series, {first} to {last}")
    if info["statuses"]:
        listed = ", ".join(f"{k} ({v})" for k, v in list(info["statuses"].items())[:5])
        lines.append(f"  marked by TÜİK: {listed}")
    lines += [f"  {c}: {n} {CHECKS[c]}" for c, n in info["checks"].items() if n]
    if report.empty:
        lines.append("  nothing missing or inconsistent found")
    return "\n".join(lines)
