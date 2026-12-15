"""``tuik.sdmx_table()``: any of TÜİK's SDMX tables as a tidy, labelled DataFrame."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import datetime, timezone

import pandas as pd

from tuik import _cache, _fetch, _range, _revisions, _sdmx
from tuik._entry import data_function
from tuik._fetch import collects_stale
from tuik._sdmx_catalog import flow
from tuik._sdmx_filter import MAX_URL, available, empty_table, narrow, resolve, series_key
from tuik._sdmx_struct import Structure, structure
from tuik._sdmx_tidy import check_totals, column_names, tidy, total_codes
from tuik._version import __version__
from tuik._warn import warn
from tuik.errors import TuikConnectionError, TuikResponseError

SOURCE = "TÜİK – Veri Portalı (SDMX)"


LANGS = ("tr", "en")


Years = tuple[int | None, int | None]


def _key(
    dataflow: str,
    lang: str = "tr",
    chosen: dict[str, list[str]] | None = None,
    years: Years | None = None,
) -> str:
    key = "sdmx-" + dataflow.lower().replace("_", "-") + ("-en" if lang == "en" else "")
    if chosen:
        digest = hashlib.sha1(json.dumps(chosen, sort_keys=True).encode()).hexdigest()
        key += "-f-" + digest[:12]
    if years:
        key += "-p-" + "-".join("" if y is None else str(y) for y in years)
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
    table_url = f"{_sdmx.DATA_BASE}/TR,{flow_id},{version}"
    url = full_url = f"{table_url}/all"
    struct = None
    chosen: dict[str, list[str]] = {}
    used: dict[str, list[str]] = {}
    checked = True
    if filters:
        struct = structure(str(row["dsd"]), str(row["dsd_version"]), refresh=refresh)
        used, _, checked = _used(flow_id, version, struct, refresh)
        chosen = resolve(filters, struct, used, flow_id)
    years = _range.requested_years()
    key = _key(flow_id, lang, chosen, years)
    cached = _cache.read_frame(key)
    if cached is not None and not refresh and _fresh(cached[1]):
        return _finish(cached[0], row, full_url, cached[1], chosen)
    # A fresh copy covering more (every year, or every row) serves this call too:
    # start/end are applied after this function, filters by narrow().
    wider = [_key(flow_id, lang, chosen)] if years else []
    wider += [full_key] if chosen else []
    for wide_key in [] if refresh else wider:
        wide = _cache.read_frame(wide_key)
        if wide is not None and _fresh(wide[1]):
            df = narrow(wide[0], struct, chosen, lang) if chosen and struct else wide[0]
            if chosen and wide_key == full_key and not years:
                _store(key, df, wide[1], flow_id)
            return _finish(df, row, full_url, wide[1], chosen)
    data_key = "all"
    if chosen and struct is not None:
        data_key = series_key(struct, used, chosen)
        if not checked or len(f"{table_url}/{data_key}") > MAX_URL:
            why = "too long a request for TÜİK" if checked else "no list of the codes in use"
            warn(
                f"These filters give {why}; downloading the whole table {flow_id} "
                f"and filtering it here.",
                UserWarning,
            )
            data_key = "all"
        else:
            url = f"{table_url}/{data_key}"
    url += _sdmx.period_query(years)
    if row["large"] and data_key == "all" and not years:
        warn(
            f"{flow_id} is a very large table; downloading it from TÜİK may take a few minutes.",
            UserWarning,
        )
    try:
        try:
            extra = {"years": years} if years else {}
            xml = _sdmx._client().fetch_data(
                flow_id, data_key, version, progress=progress, compact=True, **extra
            )
        except _sdmx.NotFound as exc:
            if data_key == "all" and not years:
                raise _sdmx.NotFound(
                    f"{exc} If TÜİK changed this table recently, run tuik.update_catalog()."
                ) from None
            xml = None  # TÜİK's 404 for a selection with no observations
        if struct is None:
            struct = structure(str(row["dsd"]), str(row["dsd_version"]), refresh=refresh)
    except TuikConnectionError:
        # An old copy of this table, or of one covering more, is better than nothing.
        for old_key in [key, *wider]:
            old = _cache.read_frame(old_key)
            if old is None:
                continue
            _fetch.note_stale(old_key, old[1])
            df = old[0]
            if chosen and struct is not None and old_key == full_key:
                df = narrow(df, struct, chosen, lang)
            return _finish(df, row, full_url, old[1], chosen)
        raise
    retrieved_at = datetime.now(timezone.utc)
    if xml is None:
        asked = [f"filters {chosen}"] if chosen else []
        asked += [f"years {years[0] or '…'}–{years[1] or '…'}"] if years else []
        warn(f"TÜİK has no data for these {' and '.join(asked)} in {flow_id}", UserWarning)
        if not used:
            used = _used(flow_id, version, struct, refresh)[0]
        return _finish(empty_table(struct, used, chosen, lang), row, url, retrieved_at, chosen)
    df = tidy(_sdmx.parse_any(xml, url, {d.id for d in struct.dimensions}), struct, lang)
    df.attrs["source_url"] = url  # kept in the cache: what was really asked of TÜİK
    if data_key == "all" and chosen and not years:
        _store(full_key, df, retrieved_at)  # its log is kept too, but not announced
    if chosen:
        df = narrow(df, struct, chosen, lang)  # also guards against a server that ignores the key
    check_totals(df, struct, lang=lang)
    _store(key, df, retrieved_at, flow_id, compare=not years)
    return _finish(df, row, url, retrieved_at, chosen)


def _used(
    flow_id: str, version: str, struct: Structure, refresh: bool
) -> tuple[dict[str, list[str]], tuple[str, str] | None, bool]:
    """Codes the table uses, its period range, and whether TÜİK confirmed the codes.

    When TÜİK cannot say which codes a table uses, every code in its code lists is
    taken instead.
    """
    try:
        used, periods = available(flow_id, version, refresh=refresh)
    except TuikResponseError:
        return {d.id: list(d.labels) for d in struct.dimensions}, None, False
    return used, periods, True


@collects_stale
def sdmx_info(dataflow: str, *, lang: str = "tr", refresh: bool = False) -> pd.DataFrame:
    """What one of TÜİK's SDMX tables holds, without downloading its data.

    Returns one row per code the table uses: ``column`` (the column name in
    :func:`tuik.get`), ``dimension`` (the SDMX id), ``dimension_name``, ``code``,
    ``label`` and ``is_total`` (``get()`` marks the code as a total). Dimensions with
    one code are listed too, and in ``attrs["constant"]``: ``get()`` leaves them out
    of its columns. ``attrs`` also holds the titles, versions and ``periods`` (first
    and last day with data, when TÜİK gives them). Prints a short summary with an
    example filter. Use the codes or labels in ``get(..., filters={...})``.

    Needs your own free TÜİK API key in ``TUIK_API_KEY``. Two small requests,
    cached; ``refresh=True`` asks TÜİK again.
    """
    if lang not in LANGS:
        raise ValueError(f'lang must be "tr" or "en", not {lang!r}')
    row = flow(dataflow)
    flow_id = str(row["id"])
    version = str(row["version"])
    if row["no_data"]:
        raise ValueError(f"TÜİK has published no data for {flow_id} yet.")
    struct = structure(str(row["dsd"]), str(row["dsd_version"]), refresh=refresh)
    used, periods, checked = _used(flow_id, version, struct, refresh)
    if not checked:
        warn(
            f"TÜİK did not say which codes {flow_id} uses; all codes in its code lists "
            f"are shown, not confirmed to have data.",
            UserWarning,
        )
    dims = list(struct.dimensions)
    rows: list[tuple[str, str, str, str, str, bool]] = []
    constant: dict[str, str] = {}
    for dim, name in zip(dims, column_names(dims, lang)):
        codes = used.get(dim.id) or list(dim.labels)
        totals = total_codes(dim, set(codes)) if len(codes) > 1 else set()
        if len(codes) == 1:
            constant[name] = dim.label(codes[0], lang)
        rows += [(name, dim.id, dim.name(lang), c, dim.label(c, lang), c in totals) for c in codes]
    info = pd.DataFrame(
        rows, columns=["column", "dimension", "dimension_name", "code", "label", "is_total"]
    ).astype({"is_total": bool})
    info.attrs = {
        "title_tr": str(row["title_tr"]),
        "title_en": str(row["title_en"]),
        "version": version,
        "dsd": str(row["dsd"]),
        "dsd_version": str(row["dsd_version"]),
        "periods": periods,
        "codes_checked": checked,
        "source_url": f"{_sdmx.CONSTRAINT_BASE}/TR,{flow_id},{version}/all/all/all",
        "constant": constant,
    }
    print(_summary(flow_id, info, lang))
    return info


def _summary(flow_id: str, info: pd.DataFrame, lang: str) -> str:
    attrs = info.attrs
    title = attrs["title_en" if lang == "en" else "title_tr"] or attrs["title_tr"]
    lines = [f"{flow_id} — {title}"]
    if attrs["periods"]:
        lines.append(f"Data from {attrs['periods'][0][:4]} to {attrs['periods'][1][:4]}")
    varying = info[~info["column"].isin(list(attrs["constant"]))]
    for column, group in varying.groupby("column", sort=False):
        labels = ", ".join(group["label"].head(6))
        more = f" … ({len(group)} codes)" if len(group) > 6 else ""
        lines.append(f"  {column}: {labels}{more}")
    fixed = info[info["column"].isin(list(attrs["constant"]))]
    shown = fixed[fixed["code"] != "_Z"]  # "not applicable"
    if len(fixed):
        listed = ", ".join(f"{c} = {v}" for c, v in zip(shown["column"], shown["label"]))
        hidden = len(fixed) - len(shown)
        extra = f"{', ' if listed else ''}{hidden} not applicable" if hidden else ""
        lines.append(f"  same in every row (in attrs['constant']): {listed}{extra}")
    parts = varying[~varying["is_total"]]
    named = parts[~parts["code"].str.startswith("_")]  # not _O "other", _Z "n/a"
    parts = named if len(named) else parts
    if len(parts):
        first = parts.iloc[0]
        lines.append(
            f'Example: tuik.get("{flow_id}", filters={{"{first["column"]}": "{first["label"]}"}})'
        )
    return "\n".join(lines)


def _store(
    key: str,
    df: pd.DataFrame,
    retrieved_at: datetime,
    announce: str | None = None,
    compare: bool = True,
) -> None:
    """Cache ``df``; with ``compare``, log what TÜİK changed since the copy it replaces.

    ``announce`` (a table id) also warns about the changes.
    """
    old = _cache.read_frame(key) if compare else None
    try:
        _cache.write_frame(key, df, retrieved_at)
        if old is None:
            return
        found = _revisions.record(key, old[0], old[1], df, retrieved_at)
    except (OSError, ValueError) as exc:
        warn(f"could not write cache: {exc}", UserWarning)
        return
    if announce is None:
        return
    since = old[1].date().isoformat()
    if found is None:
        warn(
            f"{announce} cannot be compared with the copy from {since}: TÜİK changed its "
            f"breakdowns, unit or base year",
            UserWarning,
        )
    elif len(found):
        n = len(found)
        own = "" if key == _key(announce, "tr", None) else " with the same filters= and lang="
        warn(
            f"TÜİK changed {n} value{'' if n == 1 else 's'} in {announce} since {since}; "
            f'see tuik.revisions("{announce}"){own}',
            UserWarning,
        )


def _fresh(retrieved_at: datetime) -> bool:
    return _cache.is_fresh(_cache.CacheEntry("", retrieved_at))


def _finish(
    df: pd.DataFrame,
    row: pd.Series,
    url: str,
    retrieved_at: datetime,
    chosen: dict[str, list[str]] | None = None,
) -> pd.DataFrame:
    """Set ``attrs``; ``url`` is used only when the table does not carry its own.

    Tables cached by tuik 0.8.0 and older do not.
    """
    constant = dict(df.attrs.get("constant", {}))
    df.attrs = {
        "source": f"{SOURCE}, {row['id']}",
        "source_url": df.attrs.get("source_url", url),
        "retrieved_at": retrieved_at.isoformat(),
        "tuik_version": __version__,
        "title_tr": str(row["title_tr"]),
        "title_en": str(row["title_en"]),
        "constant": constant,
    }
    if chosen:
        df.attrs["filters"] = chosen
    return df
