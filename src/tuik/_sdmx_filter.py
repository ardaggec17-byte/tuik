"""Filters for TÜİK's SDMX tables: the codes a table uses, and the rows a user asks for.

TÜİK's ``availableconstraint`` answer lists, for every dimension, only the codes the
table actually has (its code lists hold many more). It is small and cached for 7 days.
"""

from __future__ import annotations

import difflib
import json
import re
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from tuik import _cache, _fetch, _sdmx
from tuik._sdmx import CONSTRAINT_BASE
from tuik._sdmx_struct import Dimension, Structure
from tuik._sdmx_tidy import column_names, total_codes
from tuik._text import tr_fold
from tuik.errors import ISSUES_HINT, TuikConnectionError, TuikResponseError

__all__ = [
    "CACHE_DAYS",
    "MAX_URL",
    "Available",
    "available",
    "empty_table",
    "narrow",
    "parse_constraint",
    "resolve",
    "series_key",
]

CACHE_DAYS = 7
MAX_URL = 4000  # longer data URLs are not sent: the whole table is filtered here
_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_MESSAGE = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message}"
_S = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure}"
_C = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/common}"

# Codes per dimension id (in TÜİK's order), and the first and last day with data.
Available = tuple[dict[str, list[str]], tuple[str, str] | None]


def _bad(url: str, problem: str) -> TuikResponseError:
    return TuikResponseError(f"{problem} (from {url}). {ISSUES_HINT}")


def parse_constraint(xml: str, url: str) -> Available:
    """Parse an SDMX-ML 2.1 ``availableconstraint`` answer."""
    if "<!DOCTYPE" in xml[:4096] or "<!ENTITY" in xml:
        raise _bad(url, "SDMX response contains a DOCTYPE or ENTITY declaration")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise _bad(url, f"SDMX response is not well-formed XML ({exc})") from None
    region = root.find(f".//{_S}ContentConstraint/{_S}CubeRegion")
    if root.tag != _MESSAGE + "Structure" or region is None:
        raise _bad(url, "expected an SDMX ContentConstraint with a CubeRegion")
    codes: dict[str, list[str]] = {}
    periods: tuple[str, str] | None = None
    for kv in region.findall(_C + "KeyValue"):
        rng = kv.find(_C + "TimeRange")
        if rng is not None:
            start = rng.findtext(_C + "StartPeriod") or ""
            end = rng.findtext(_C + "EndPeriod") or ""
            if start and end:
                periods = (start[:10], end[:10])
            continue
        codes[kv.get("id", "")] = [(v.text or "").strip() for v in kv.findall(_C + "Value")]
    return codes, periods


def _key(dataflow: str, version: str) -> str:
    return "sdmx-avail-" + dataflow.lower().replace("_", "-") + "-v" + version.replace(".", "-")


def available(dataflow: str, version: str, *, refresh: bool = False) -> Available:
    """The codes ``dataflow`` uses (cached for 7 days; ``refresh`` downloads again).

    An older copy is used, with a warning, when TÜİK cannot be reached.
    """
    key = _key(dataflow, version)
    entry = _cache.read(key)
    cached: Available | None = None
    if entry is not None:
        try:
            data = json.loads(entry.payload)
            cached = data["codes"], (tuple(data["periods"]) if data["periods"] else None)
        except (ValueError, KeyError, TypeError):
            pass  # unusable cache: download again
        if (
            cached is not None
            and not refresh
            and _cache.is_fresh(entry, timedelta(days=CACHE_DAYS))
        ):
            return cached
    url = f"{CONSTRAINT_BASE}/TR,{dataflow},{version}/all/all/all"
    try:
        xml = _sdmx._client().fetch_constraint(dataflow, version)
    except TuikConnectionError:
        if entry is None or cached is None:
            raise
        _fetch.note_stale(key, entry.retrieved_at)
        return cached
    codes, periods = parse_constraint(xml, url)
    payload = json.dumps({"codes": codes, "periods": periods}, ensure_ascii=False)
    _cache.write(key, payload, datetime.now(timezone.utc))
    return codes, periods


def _fold(text: object) -> str:
    return _NON_ALNUM.sub("_", tr_fold(str(text))).strip("_")


def _dimension(
    key: object, struct: Structure, by_name: dict[str, Dimension], dataflow: str
) -> Dimension:
    found = by_name.get(_fold(key))
    if found is not None:
        return found
    names = sorted({n for n in by_name if n})
    close = difflib.get_close_matches(_fold(key), names, n=3, cutoff=0.6)
    hint = f" Did you mean {', '.join(close)}?" if close else ""
    raise ValueError(
        f"{dataflow} has no column {key!r}.{hint} "
        f'See the columns and codes with tuik.sdmx_info("{dataflow}").'
    )


def _codes_for(value: object, dim: Dimension, used: list[str], key: object, dataflow: str) -> str:
    text = str(value).strip()
    if text in used:
        return text
    if isinstance(value, (float, np.floating)) and float(value).is_integer():
        text = str(int(value))  # pandas reads codes with a gap as floats: 1 becomes 1.0
        if text in used:
            return text
    by_code = [c for c in used if c.lower() == text.lower()]
    if len(by_code) == 1:
        return by_code[0]
    want = tr_fold(text)
    by_label = [
        c for c in used if want in (tr_fold(dim.label(c, "tr")), tr_fold(dim.label(c, "en")))
    ]
    if len(by_label) == 1:
        return by_label[0]
    if len(by_label) > 1:
        raise ValueError(
            f"{text!r} matches more than one code in {key!r} ({', '.join(by_label)}); "
            f"pass the code instead."
        )
    if text in dim.labels or want in {tr_fold(v) for v in dim.labels.values()}:
        problem = f"{text!r} is in TÜİK's code list for {key!r} but not in this table."
    else:
        problem = f"{key!r} has no code or label {text!r}."
    options = {dim.label(c, "tr"): c for c in used}
    close = difflib.get_close_matches(text, list(options) + used, n=3, cutoff=0.6)
    hint = f" Did you mean {', '.join(close)}?" if close else ""
    raise ValueError(f'{problem}{hint} See the codes with tuik.sdmx_info("{dataflow}").')


def resolve(
    filters: Mapping[str, object] | None,
    struct: Structure,
    used: dict[str, list[str]],
    dataflow: str,
) -> dict[str, list[str]]:
    """The codes asked for, by dimension id; ``{}`` when nothing is filtered.

    A key is a column name (Turkish or English) or a dimension id; a value is a
    code or a label (either language), or a list of them. Case and Turkish
    letters do not matter. A code wins over a label that reads the same.
    """
    if not filters:
        return {}
    dims = list(struct.dimensions)
    by_name: dict[str, Dimension] = {}
    for lang in ("tr", "en"):
        for dim, name in zip(dims, column_names(dims, lang)):
            by_name.setdefault(name, dim)
            by_name.setdefault(_fold(dim.name(lang)), dim)
    for dim in dims:
        by_name.setdefault(_fold(dim.id), dim)
    chosen: dict[str, list[str]] = {}
    for key, value in filters.items():
        dim = _dimension(key, struct, by_name, dataflow)
        values = value if isinstance(value, (list, tuple, set, frozenset)) else [value]
        if not values:
            raise ValueError(f"The filter for {key!r} is empty.")
        codes = used.get(dim.id) or list(dim.labels)
        picked = {_codes_for(v, dim, codes, key, dataflow) for v in values}
        chosen[dim.id] = sorted(picked | set(chosen.get(dim.id, [])))
    return chosen


def series_key(struct: Structure, used: dict[str, list[str]], chosen: dict[str, list[str]]) -> str:
    """The SDMX series key: every dimension in order, its codes joined by ``+``.

    TÜİK answers an empty (wildcard) position with HTTP 404, so dimensions that
    are not filtered get every code the table uses.
    """
    parts = []
    for dim in struct.dimensions:
        codes = chosen.get(dim.id) or used.get(dim.id) or list(dim.labels)
        parts.append("+".join(codes))
    return ".".join(parts)


def narrow(
    df: pd.DataFrame, struct: Structure, chosen: dict[str, list[str]], lang: str
) -> pd.DataFrame:
    """The rows of a tidy table that match ``chosen``, tidied the way ``tidy`` would.

    Columns left with one code move to ``attrs["constant"]`` and ``is_total`` is
    worked out again from the rows that remain.
    """
    dims = list(struct.dimensions)
    names = dict(zip((d.id for d in dims), column_names(dims, lang)))
    keep = np.ones(len(df), dtype=bool)
    for dim_id, codes in chosen.items():
        col = f"{names.get(dim_id, '')}_code"
        if col in df.columns:
            keep &= df[col].isin(codes).to_numpy()
    out = df.loc[keep].reset_index(drop=True)
    old_constant = dict(df.attrs.get("constant", {}))
    constant: dict[str, str] = {}
    is_total = np.zeros(len(out), dtype=bool)
    by_name = {names[d.id]: d for d in dims}
    for col in [c for c in df.columns if c.endswith("_code")]:
        name = col.removesuffix("_code")
        codes_s = out[col]
        if codes_s.nunique() <= 1:
            if len(codes_s):
                constant[name] = str(out[name].iloc[0])
            out = out.drop(columns=[name, col])
            continue
        dim = by_name.get(name, Dimension(name, name))
        is_total |= codes_s.isin(total_codes(dim, set(codes_s.unique()))).to_numpy()
    order = [n for n in names.values() if n in old_constant or n in constant]
    order += [n for n in {**old_constant, **constant} if n not in order]
    out["is_total"] = pd.Series(is_total, dtype=bool)
    out.attrs = {**df.attrs, "constant": {n: {**old_constant, **constant}[n] for n in order}}
    return out


def empty_table(
    struct: Structure, used: dict[str, list[str]], chosen: dict[str, list[str]], lang: str
) -> pd.DataFrame:
    """A table with no rows but the columns and dtypes ``tidy`` gives for this selection."""
    dims = list(struct.dimensions)
    cols: dict[str, pd.Series] = {
        "period": pd.Series(dtype=object),
        "date": pd.Series(dtype="datetime64[ns]"),
    }
    constant: dict[str, str] = {}
    for dim, name in zip(dims, column_names(dims, lang)):
        codes = chosen.get(dim.id) or used.get(dim.id) or list(dim.labels)
        if len(codes) == 1:
            constant[name] = dim.label(codes[0], lang)
            continue
        cols[name] = pd.Series(dtype=object)
        cols[f"{name}_code"] = pd.Series(dtype=object)
    cols["is_total"] = pd.Series(dtype=bool)
    cols["value"] = pd.Series(dtype="float64")
    cols["status"] = pd.Series(dtype=object)
    df = pd.DataFrame(cols)
    df.attrs["constant"] = constant
    return df
