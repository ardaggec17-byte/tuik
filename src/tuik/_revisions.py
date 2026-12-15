"""Compare two downloads of the same SDMX table, and keep a log of what changed."""

from __future__ import annotations

from datetime import datetime

import pandas as pd

from tuik import _cache
from tuik._sdmx_tidy import period_kind

HEAD = ["change", "period", "date"]
TAIL = ["old", "new", "difference", "old_retrieved", "new_retrieved"]
_TOLERANCE = 1e-9  # relative: the cache and TÜİK may write the same number differently


def log_key(key: str) -> str:
    """Cache key of the log for the table cached under ``key``."""
    return "sdmx-rev-" + key.removeprefix("sdmx-")


def _breakdowns(df: pd.DataFrame) -> list[str]:
    return [c.removesuffix("_code") for c in df.columns if c.endswith("_code")]


def _latest(df: pd.DataFrame) -> dict[str, pd.Timestamp]:
    """Last date with a value, for annual, monthly… rows apart."""
    valued = df[df["value"].notna()]
    kinds = valued["period"].map({p: period_kind(p) for p in valued["period"].unique()})
    return {str(kind): date for kind, date in valued.groupby(kinds)["date"].max().items()}


def compare(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame | None:
    """Values ``"revised"``, ``"removed"`` or ``"added"`` for periods ``old`` covers.

    Periods newer than the last one in ``old`` are news, not revisions. Returns None
    when the rows cannot be matched: the breakdowns or a constant (such as the base
    year of an index) changed.
    """
    was, now = old.attrs.get("constant", {}), new.attrs.get("constant", {})
    if any(was[name] != now[name] for name in was.keys() & now.keys()):
        return None
    names = _breakdowns(new) + [n for n in _breakdowns(old) if n not in _breakdowns(new)]
    if set(_breakdowns(old)) == set(_breakdowns(new)):
        keys = [f"{n}_code" for n in names]
    else:
        # A breakdown with one category is a constant, which has a label but no code.
        keys = list(names)
        for n in names:
            if (n not in old and n not in was) or (n not in new and n not in now):
                return None
        old = old.assign(**{n: was[n] for n in names if n not in old})
        new = new.assign(**{n: now[n] for n in names if n not in new})
    keys = [*keys, "period"]
    if old.duplicated(keys).any() or new.duplicated(keys).any():
        return None
    shown = [*names, *(f"{n}_code" for n in names if f"{n}_code" in keys)]
    columns = list(dict.fromkeys([*keys, "date", *shown, "value"]))
    both = old[columns].merge(new[columns], on=keys, how="outer", suffixes=("_old", "_new"))
    for col in columns:
        if col not in keys and col != "value":
            both[col] = both[f"{col}_new"].where(both[f"{col}_new"].notna(), both[f"{col}_old"])
    a, b = both["value_old"], both["value_new"]
    size = pd.concat([a.abs(), b.abs()], axis=1).max(axis=1)
    change = pd.Series("", index=both.index, dtype=object)
    change[a.notna() & b.notna() & ((a - b).abs() > _TOLERANCE * size)] = "revised"
    change[a.notna() & b.isna()] = "removed"
    kinds = both["period"].map({p: period_kind(p) for p in both["period"].unique()})
    latest = pd.to_datetime(kinds.map(_latest(old)))
    change[a.isna() & b.notna() & (both["date"] <= latest)] = "added"
    both = both.assign(change=change, old=a, new=b, difference=b - a)
    columns = [*HEAD, *(c for n in names for c in (n, f"{n}_code") if c in both)]
    found: pd.DataFrame = both.loc[change != "", [*columns, "old", "new", "difference"]]
    return found.sort_values(["date", "period"], kind="stable").reset_index(drop=True)


def read_log(key: str) -> pd.DataFrame | None:
    """Every change recorded for the table cached under ``key``; None if never compared."""
    kept = _cache.read_frame(log_key(key))
    return None if kept is None else kept[0]


def record(
    key: str, old: pd.DataFrame, old_at: datetime, new: pd.DataFrame, new_at: datetime
) -> pd.DataFrame | None:
    """Add the differences between two copies to the log; returns them (see ``compare``)."""
    found = compare(old, new)
    if found is None:
        return None
    found = found.assign(
        old_retrieved=old_at.date().isoformat(), new_retrieved=new_at.date().isoformat()
    ).astype({"old_retrieved": object, "new_retrieved": object})
    log = read_log(key)
    since = log.attrs.get("since") if log is not None else None
    if log is not None and len(log):
        middle = [c for c in found.columns if c not in HEAD + TAIL]
        middle += [c for c in log.columns if c not in HEAD + TAIL + middle]
        parts = [log, found] if len(found) else [log]
        whole = pd.concat(parts, ignore_index=True)[[*HEAD, *middle, *TAIL]]
        whole[middle] = whole[middle].astype(object).where(whole[middle].notna(), "")
    else:
        whole = found
    whole.attrs = {"since": since or old_at.isoformat()}
    _cache.write_frame(log_key(key), whole, new_at)
    return found
