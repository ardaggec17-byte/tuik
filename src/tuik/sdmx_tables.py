"""``tuik.sdmx_table()``: any of TÜİK's SDMX tables as a tidy, labelled DataFrame."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import datetime, timezone

import pandas as pd

from tuik import _cache, _fetch, _sdmx
from tuik._entry import data_function
from tuik._fetch import collects_stale
from tuik._sdmx_catalog import flow
from tuik._sdmx_filter import MAX_URL, available, narrow, resolve, series_key
from tuik._sdmx_struct import structure
from tuik._sdmx_tidy import check_totals, tidy
from tuik._version import __version__
from tuik._warn import warn
from tuik.errors import TuikConnectionError

SOURCE = "TÜİK – Veri Portalı (SDMX)"


LANGS = ("tr", "en")


def _key(dataflow: str, lang: str = "tr", chosen: dict[str, list[str]] | None = None) -> str:
    key = "sdmx-" + dataflow.lower().replace("_", "-") + ("-en" if lang == "en" else "")
    if chosen:
        digest = hashlib.sha1(json.dumps(chosen, sort_keys=True).encode()).hexdigest()
        key += "-f-" + digest[:12]
    return key


@data_function("monthly", "see tuik.search()")
@collects_stale
def sdmx_table(
    dataflow: str,
    *,
    filters: Mapping[str, object] | None = None,
    lang: str = "tr",
    progress: bool = True,
    refresh: bool = False,
) -> pd.DataFrame:
    """Download one of TÜİK's SDMX tables (an id such as ``"DF_TUFE_SDMX_TT01"``).

    Returns one row per observation: ``period`` (as published), ``date`` (first day
    of the period), a label column and a ``_code`` column for every dimension that
    varies, ``is_total`` (the row is a total of other rows in the table), ``value``
    and ``status``. Dimensions with a single value are listed in
    ``df.attrs["constant"]``. Find ids with :func:`tuik.search`.

    ``filters`` downloads only some rows: ``{"alici_ortam": "Deniz"}`` or
    ``{"UNIT_MEASURE": ["PT"]}``. Keys are column names (Turkish or English) or
    dimension ids; values are codes or labels, alone or in a list. See what a table
    holds with :func:`tuik.sdmx_info`. ``lang="en"`` gives English labels and
    column names. ``progress=False`` hides the progress line of long downloads.

    Needs your own free TÜİK API key in ``TUIK_API_KEY``. The table is cached for 7
    days; ``refresh=True`` downloads it again.
    """
    if lang not in LANGS:
        raise ValueError(f'lang must be "tr" or "en", not {lang!r}')
    row = flow(dataflow)
    flow_id = str(row["id"])
    version = str(row["version"])
    if row["no_data"]:
        raise ValueError(f"TÜİK has published no data for {flow_id} yet.")
    full_key = _key(flow_id, lang)
    url = f"{_sdmx.DATA_BASE}/TR,{flow_id},{version}/all"
    struct = None
    chosen: dict[str, list[str]] = {}
    used: dict[str, list[str]] = {}
    if filters:
        struct = structure(str(row["dsd"]), str(row["dsd_version"]), refresh=refresh)
        used = available(flow_id, version, refresh=refresh)[0]
        chosen = resolve(filters, struct, used, flow_id)
    key = _key(flow_id, lang, chosen)
    cached = _cache.read_frame(key)
    if cached is not None and not refresh and _fresh(cached[1]):
        return _finish(cached[0], row, url, cached[1], chosen)
    if chosen and not refresh and struct is not None:
        full = _cache.read_frame(full_key)
        if full is not None and _fresh(full[1]):
            df = narrow(full[0], struct, chosen, lang)
            _store(key, df, full[1])
            return _finish(df, row, url, full[1], chosen)
    data_key = "all"
    if chosen and struct is not None:
        data_key = series_key(struct, used, chosen)
        if len(f"{_sdmx.DATA_BASE}/TR,{flow_id},{version}/{data_key}") > MAX_URL:
            warn(
                f"These filters make too long a request for TÜİK; downloading the whole "
                f"table {flow_id} and filtering it here.",
                UserWarning,
            )
            data_key = "all"
        else:
            url = f"{_sdmx.DATA_BASE}/TR,{flow_id},{version}/{data_key}"
    if row["large"] and data_key == "all":
        warn(
            f"{flow_id} is over 100 MB as downloaded from TÜİK; this may take a few minutes.",
            UserWarning,
        )
    try:
        try:
            xml = _sdmx._client().fetch_data(flow_id, data_key, version)
        except _sdmx.NotFound:
            if data_key == "all":
                raise
            xml = None
        if struct is None:
            struct = structure(str(row["dsd"]), str(row["dsd_version"]), refresh=refresh)
    except TuikConnectionError:
        if cached is None:
            raise
        _fetch.note_stale(key, cached[1])
        return _finish(cached[0], row, url, cached[1], chosen)
    retrieved_at = datetime.now(timezone.utc)
    if xml is None:
        warn(f"TÜİK has no data for these filters in {flow_id}: {chosen}", UserWarning)
        df = tidy([], struct, lang)
        return _finish(df, row, url, retrieved_at, chosen)
    df = tidy(_sdmx.parse_any(xml, url), struct, lang)
    if data_key == "all" and chosen:
        _store(full_key, df, retrieved_at)
    if chosen:
        df = narrow(df, struct, chosen, lang)  # also guards against a server that ignores the key
    check_totals(df, struct, lang=lang)
    _store(key, df, retrieved_at)
    return _finish(df, row, url, retrieved_at, chosen)


def _store(key: str, df: pd.DataFrame, retrieved_at: datetime) -> None:
    try:
        _cache.write_frame(key, df, retrieved_at)
    except (OSError, ValueError) as exc:
        warn(f"could not write cache: {exc}", UserWarning)


def _fresh(retrieved_at: datetime) -> bool:
    return _cache.is_fresh(_cache.CacheEntry("", retrieved_at))


def _finish(
    df: pd.DataFrame,
    row: pd.Series,
    url: str,
    retrieved_at: datetime,
    chosen: dict[str, list[str]] | None = None,
) -> pd.DataFrame:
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
    if chosen:
        df.attrs["filters"] = chosen
    return df
