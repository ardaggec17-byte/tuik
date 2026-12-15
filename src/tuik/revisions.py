"""``tuik.revisions()``: values TÜİK changed after first publishing them."""

from __future__ import annotations

import warnings
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone

import pandas as pd

from tuik._fetch import collects_stale
from tuik._revisions import HEAD, TAIL, read_log
from tuik._sdmx_catalog import flow
from tuik.registry import get
from tuik.sdmx_tables import _key

_RECENT = timedelta(days=1)


@collects_stale
def revisions(
    dataflow: str,
    *,
    filters: Mapping[str, object] | None = None,
    lang: str = "tr",
    progress: bool = True,
    refresh: bool = False,
) -> pd.DataFrame:
    """List the values TÜİK changed in an SDMX table since you first downloaded it.

    TÜİK revises published figures without listing the changes. tuik compares every
    new download of a table with the copy in its cache and keeps a log; this function
    downloads the table again (unless the copy is less than a day old, or always with
    ``refresh=True``) and returns the whole log. Each row has ``change`` (``"revised"``,
    ``"removed"``, or ``"added"`` for a value that filled a past period), ``period``,
    ``date``, the breakdowns, ``old``, ``new``, ``difference`` and the days the two
    copies were downloaded. Newer periods are not revisions.

    The first call only keeps a copy to compare with later. A table downloaded with
    other ``filters`` or another ``lang`` has its own log; downloads limited with
    ``start``/``end`` are not compared. ``clear_cache()`` deletes the copies and logs.
    """
    flow_id = str(flow(dataflow)["id"])
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "TÜİK changed", UserWarning)  # listed here
        df = get(flow_id, filters=filters, lang=lang, progress=progress, refresh=refresh)
        age = datetime.now(timezone.utc) - datetime.fromisoformat(df.attrs["retrieved_at"])
        if not refresh and age > _RECENT:
            df = get(flow_id, filters=filters, lang=lang, progress=progress, refresh=True)
    log = read_log(_key(flow_id, lang, df.attrs.get("filters")))
    today = df.attrs["retrieved_at"][:10]
    if log is None:
        names = [
            c for c in df.columns if c not in ("period", "date", "is_total", "value", "status")
        ]
        out = pd.DataFrame({c: pd.Series(dtype=object) for c in [*HEAD, *names, *TAIL]})
        print(f"{flow_id}: first copy kept ({today}); later downloads are compared with it.")
    else:
        out = log
        since = str(log.attrs["since"])[:10]
        counts = log["change"].value_counts()
        listed = ", ".join(
            f"{counts[k]} {k}" for k in ("revised", "removed", "added") if k in counts
        )
        print(f"{flow_id}: {listed or 'no changed values'} between {since} and {today}.")
    out.attrs = {k: v for k, v in df.attrs.items() if k != "constant"}
    return out
