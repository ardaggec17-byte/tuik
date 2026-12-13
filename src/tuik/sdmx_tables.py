"""``tuik.sdmx_table()``: any of TÜİK's SDMX tables as a tidy, labelled DataFrame."""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from tuik import _cache, _fetch, _sdmx
from tuik._entry import data_function
from tuik._fetch import collects_stale
from tuik._sdmx_catalog import flow
from tuik._sdmx_struct import structure
from tuik._sdmx_tidy import check_totals, tidy
from tuik._version import __version__
from tuik._warn import warn
from tuik.errors import TuikConnectionError

SOURCE = "TÜİK – Veri Portalı (SDMX)"


def _key(dataflow: str) -> str:
    return "sdmx-" + dataflow.lower().replace("_", "-")


@data_function("monthly", "see tuik.search()")
@collects_stale
def sdmx_table(dataflow: str, *, refresh: bool = False) -> pd.DataFrame:
    """Download one of TÜİK's SDMX tables (an id such as ``"DF_TUFE_SDMX_TT01"``).

    Returns one row per observation: ``period`` (as published), ``date`` (first day
    of the period), a label column and a ``_code`` column for every dimension that
    varies, ``is_total`` (the row is a total of other rows in the table), ``value``
    and ``status``. Dimensions with a single value are listed in
    ``df.attrs["constant"]``. Find ids with :func:`tuik.search`.

    Needs your own free TÜİK API key in ``TUIK_API_KEY``. The table is cached for 7
    days; ``refresh=True`` downloads it again.
    """
    row = flow(dataflow)
    flow_id = str(row["id"])
    if row["no_data"]:
        raise ValueError(f"TÜİK has published no data for {flow_id} yet.")
    key = _key(flow_id)
    url = f"{_sdmx.DATA_BASE}/TR,{flow_id},{row['version']}/all"
    cached = _cache.read_frame(key)
    if cached is not None and not refresh and _fresh(cached[1]):
        return _finish(cached[0], row, url, cached[1])
    if row["large"]:
        warn(
            f"{flow_id} is over 100 MB as downloaded from TÜİK; this may take a few minutes.",
            UserWarning,
        )
    try:
        xml = _sdmx._client().fetch_data(flow_id, "all", str(row["version"]))
        struct = structure(str(row["dsd"]), str(row["dsd_version"]), refresh=refresh)
    except TuikConnectionError:
        if cached is None:
            raise
        _fetch.note_stale(key, cached[1])
        return _finish(cached[0], row, url, cached[1])
    df = tidy(_sdmx.parse_any(xml, url), struct)
    check_totals(df, struct)
    retrieved_at = datetime.now(timezone.utc)
    try:
        _cache.write_frame(key, df, retrieved_at)
    except (OSError, ValueError) as exc:
        warn(f"could not write cache: {exc}", UserWarning)
    return _finish(df, row, url, retrieved_at)


def _fresh(retrieved_at: datetime) -> bool:
    return _cache.is_fresh(_cache.CacheEntry("", retrieved_at))


def _finish(df: pd.DataFrame, row: pd.Series, url: str, retrieved_at: datetime) -> pd.DataFrame:
    constant = dict(df.attrs.get("constant", {}))
    df.attrs = {
        "source": f"{SOURCE}, {row['id']}",
        "source_url": url,
        "retrieved_at": retrieved_at.isoformat(),
        "tuik_version": __version__,
        "title_tr": str(row["title_tr"]),
        "title_en": str(row["title_en"]),
        "constant": constant,
    }
    return df
