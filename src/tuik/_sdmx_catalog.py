"""The bundled list of TÜİK's SDMX tables (dataflows): metadata only, never data.

Regenerate with ``python scripts/build_sdmx_catalog.py <bulk_dir>``.
"""

from __future__ import annotations

import difflib
from importlib import resources
from io import StringIO

import pandas as pd

_CATALOG: pd.DataFrame | None = None


def sdmx_catalog() -> pd.DataFrame:
    """One row per SDMX table: id, version, structure, titles, topic, frequency, flags."""
    global _CATALOG
    if _CATALOG is None:
        text = (
            resources.files("tuik")
            .joinpath("data")
            .joinpath("sdmx_catalog.csv")
            .read_text(encoding="utf-8")
        )
        table = pd.read_csv(StringIO(text), dtype=str, keep_default_na=False)
        for col in ("no_data", "large"):
            table[col] = table[col] == "True"
        _CATALOG = table
    out: pd.DataFrame = _CATALOG.copy()
    return out


def flow(dataflow: str) -> pd.Series:
    """The catalog row of SDMX table ``dataflow`` (case-insensitive); unknown ids raise."""
    if not isinstance(dataflow, str):
        raise TypeError(f"SDMX table id must be a str, not {type(dataflow).__name__}")
    table = sdmx_catalog()
    by_key = {i.upper(): i for i in table["id"]}
    key = dataflow.strip().upper()
    if key not in by_key:
        msg = f"Unknown SDMX table {dataflow!r}."
        close = difflib.get_close_matches(key, list(by_key), n=3, cutoff=0.6)
        if close:
            msg += " Did you mean: " + ", ".join(by_key[k] for k in close) + "?"
        else:
            msg += " See tuik.search()."
        raise ValueError(msg)
    row: pd.Series = table[table["id"] == by_key[key]].iloc[0]
    return row
