"""Catalog of the 50 portal datasets and generic access to the supported ones."""

from __future__ import annotations

import difflib
import warnings
from collections.abc import Iterable
from importlib import resources
from io import StringIO

import pandas as pd

from tuik import _nip
from tuik._fetch import collects_stale
from tuik._http import BASE
from tuik._text import tr_fold

_COLUMNS = ["name", "title_tr", "topic", "function", "supported", "page"]
_CATALOG: pd.DataFrame | None = None


def _catalog() -> pd.DataFrame:
    global _CATALOG
    if _CATALOG is None:
        text = (
            resources.files("tuik")
            .joinpath("data")
            .joinpath("catalog.csv")
            .read_text(encoding="utf-8")
        )
        df = pd.read_csv(StringIO(text), dtype=str, keep_default_na=False)
        df["supported"] = df["supported"] == "true"
        df["function"] = df["function"].replace("", pd.NA).astype("string")
        _CATALOG = df[_COLUMNS]
    return _CATALOG


def _fold(name: str) -> str:
    return tr_fold(name).replace(" ", "")


def datasets() -> pd.DataFrame:
    """List the 50 datasets of the TÜİK population portal.

    Columns: ``name`` (TÜİK name, e.g. ``"CanliDogum"``), ``title_tr`` (Turkish
    title), ``topic``, ``function`` (named ``tuik`` function that wraps it, else
    ``<NA>``), ``supported`` (whether :func:`dataset` can fetch it) and ``page``.

    Deprecated: use :func:`tuik.search` to list datasets and :func:`tuik.get` to
    download them.
    """
    warnings.warn(
        "tuik.datasets() is deprecated and will be removed in a future version; "
        "use tuik.search() to list datasets and tuik.get(id) to download them.",
        FutureWarning,
        stacklevel=2,
    )
    out: pd.DataFrame = _catalog().copy()
    return out


@collects_stale
def dataset(
    name: str,
    province: None | str | int | Iterable[str | int] = None,
    year: None | int | Iterable[int] = None,
    refresh: bool = False,
) -> pd.DataFrame:
    """Fetch one supported dataset as a tidy table.

    ``name`` is a TÜİK dataset name from :func:`datasets` (case and spaces are
    ignored). ``province`` is ``None`` for Türkiye, ``"all"`` for every province,
    or a province name/plate code (or a list of them). ``year`` filters years.
    Datasets that need extra filters are not supported by ``dataset()``.

    Deprecated: use :func:`tuik.get` with an id from :func:`tuik.search`; it covers
    these tables and more, with tidy English column names and checks.

    Value columns are nullable: ``Int64`` for counts, ``Float64`` for rates and
    ratios, and ``string`` for text; missing values are ``<NA>``.
    """
    warnings.warn(
        "tuik.dataset() is deprecated and will be removed in a future version; "
        "use tuik.get(id) with an id from tuik.search() (tidy columns, more tables).",
        FutureWarning,
        stacklevel=3,
    )
    if not isinstance(name, str):
        raise TypeError(f"dataset name must be a str, not {type(name).__name__}")
    cat = _catalog()
    by_key = {_fold(n): n for n in cat["name"]}
    key = _fold(name)
    if key not in by_key:
        msg = f"Unknown dataset {name!r}."
        close = difflib.get_close_matches(key, list(by_key), n=3, cutoff=0.6)
        if close:
            msg += " Did you mean: " + ", ".join(by_key[k] for k in close) + "?"
        raise ValueError(msg)
    canonical = by_key[key]
    row = cat[cat["name"] == canonical].iloc[0]
    if not row["supported"]:
        if pd.notna(row["function"]):
            raise ValueError(
                f"Dataset {canonical!r} is available through tuik.{row['function']}(); "
                "it is not supported by tuik.dataset()."
            )
        raise ValueError(
            f"Dataset {canonical!r} requires extra filters and is not supported by tuik.dataset(). "
            "See tuik.datasets() for the supported datasets."
        )
    level, codes = _nip.select(province)
    df, retrieved = _nip.load(canonical, level, refresh)
    return _nip.finalize(df, codes, year, f"{BASE}/?value={row['page']}", [canonical], [retrieved])
