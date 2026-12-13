"""The bundled catalog of validated datasets and ``tuik.get()``, the single way in."""

from __future__ import annotations

import difflib
import importlib
import inspect
from collections.abc import Callable
from importlib import resources
from io import StringIO
from typing import Any

import pandas as pd

from tuik._fetch import collects_stale
from tuik._sdmx_catalog import flow
from tuik._text import tr_fold

_REGISTRY: pd.DataFrame | None = None


def registry() -> pd.DataFrame:
    """The catalog: one row per dataset id (cached, read from ``data/registry.csv``)."""
    global _REGISTRY
    if _REGISTRY is None:
        text = (
            resources.files("tuik")
            .joinpath("data")
            .joinpath("registry.csv")
            .read_text(encoding="utf-8")
        )
        _REGISTRY = pd.read_csv(StringIO(text), dtype=str, keep_default_na=False)
    out: pd.DataFrame = _REGISTRY.copy()
    return out


def _row(name: str) -> pd.Series:
    if not isinstance(name, str):
        raise TypeError(f"dataset id must be a str, not {type(name).__name__}")
    table = registry()
    by_key = {tr_fold(i): i for i in table["id"]}
    key = tr_fold(name).replace(" ", "_")
    if key not in by_key:
        msg = f"Unknown dataset {name!r}."
        close = difflib.get_close_matches(key, list(by_key), n=3, cutoff=0.6)
        if close:
            msg += " Did you mean: " + ", ".join(by_key[k] for k in close) + "?"
        else:
            msg += " See tuik.search()."
        raise ValueError(msg)
    row: pd.Series = table[table["id"] == by_key[key]].iloc[0]
    return row


def resolve(name: str) -> Callable[..., pd.DataFrame]:
    """The function that loads dataset ``name``; unknown ids raise ``ValueError``."""
    loader = str(_row(name)["loader"])
    module_name, _, attr = loader.rpartition(".")
    module = importlib.import_module(f"tuik.{module_name}" if module_name else "tuik")
    func: Callable[..., pd.DataFrame] = getattr(module, attr)
    return func


@collects_stale
def get(name: str, /, **kwargs: Any) -> pd.DataFrame:
    """Download dataset ``name`` from the catalog as a tidy, validated table.

    ``name`` is an id shown by :func:`tuik.search` (e.g. ``"inflation"``); it is never
    guessed: an unknown id raises ``ValueError`` and nothing is downloaded. Keyword
    arguments go to the dataset's own function, e.g. ``start``/``end`` (date range),
    ``province``, ``save="file.xlsx"`` and filters such as ``sex="female"``.
    """
    if isinstance(name, str) and name.strip().upper().startswith("DF_"):
        # one of TÜİK's SDMX tables (see tuik.search()); never a catalog id
        from tuik import sdmx_tables

        dataflow = str(flow(name)["id"])
        if "province" in kwargs:
            raise ValueError(f"{dataflow!r} has no province level")
        _check_kwargs(sdmx_tables.sdmx_table, kwargs, dataflow)
        sdmx: pd.DataFrame = sdmx_tables.sdmx_table(dataflow, **kwargs)
        return sdmx
    row = _row(name)
    if "province" in kwargs and "province" not in str(row["levels"]).split(";"):
        raise ValueError(f"{row['id']!r} has no province level")
    func = resolve(name)
    _check_kwargs(func, kwargs, str(row["id"]))
    return func(**kwargs)


def _check_kwargs(func: Callable[..., pd.DataFrame], kwargs: dict[str, Any], name: str) -> None:
    params = inspect.signature(func).parameters
    if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values()):
        return
    for key in kwargs:
        if key not in params or params[key].kind is inspect.Parameter.POSITIONAL_ONLY:
            raise TypeError(f"unexpected argument {key!r} for dataset {name!r}")
