"""``tuik.download()``: save many tables to a folder, one after another."""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from tuik import _save
from tuik._fetch import collects_stale
from tuik._sdmx_catalog import flow
from tuik.errors import TuikAuthError, TuikConnectionError, TuikError
from tuik.registry import _row, get
from tuik.sdmx_tables import LANGS

COLUMNS = ["id", "status", "rows", "file", "error"]
_GIVE_UP = 3  # connection failures in a row: TÜİK is down, not one table


def _known(name: str) -> tuple[str, bool, bool]:
    """The id as the catalog writes it, whether it is an SDMX table, and is empty."""
    if isinstance(name, str) and name.strip().upper().startswith("DF_"):
        row = flow(name)
        return str(row["id"]), True, bool(row["no_data"])
    dataset = str(_row(name)["id"])
    if dataset == "province_shapes":
        raise ValueError('boundaries are not a table; use tuik.province_shapes(save="….gpkg")')
    return dataset, False, False


def _save_whole(df: pd.DataFrame, path: Path, csv_format: str) -> None:
    """Write under a temporary name, so a half-written file never has the real one."""
    part = path.with_name(f".part-{path.name}")
    try:
        _save.write_file(df, _save.SavePlan(part, path.suffix, csv_format))
        os.replace(part, path)
    finally:
        part.unlink(missing_ok=True)


@collects_stale
def download(
    tables: str | Iterable[str],
    folder: str | os.PathLike[str],
    *,
    format: str = "csv",
    csv_format: str = "excel",
    lang: str = "tr",
    overwrite: bool = False,
) -> pd.DataFrame:
    """Download several tables and save each to its own file in ``folder``.

    ``tables`` are ids shown by :func:`tuik.search`: SDMX tables (``"DF_…"``) or catalog
    datasets. Files are named ``<id>.<format>``; ``format`` is csv, xlsx, dta, sav or
    parquet, ``csv_format`` is ``"excel"`` or ``"international"``, and ``lang="en"``
    gives SDMX tables in English.

    Tables are downloaded one at a time, with the pause TÜİK's service needs, so a long
    list takes a while. Existing files are skipped: run the same call again to go on
    after an interruption (``overwrite=True`` downloads everything again). A table that
    fails does not stop the others, but a missing API key or three connection failures
    in a row do.

    Returns one row per table: ``id``, ``status`` (``"saved"``, ``"skipped"``,
    ``"no data"``, ``"failed"`` or ``"not tried"``), ``rows``, ``file`` and ``error``.
    """
    if lang not in LANGS:
        raise ValueError(f'lang must be "tr" or "en", not {lang!r}')
    names = [tables] if isinstance(tables, str) else list(tables)
    wanted = list(dict.fromkeys(_known(name) for name in names))
    if not wanted:
        raise ValueError("no tables to download; find ids with tuik.search()")
    ext = "." + format.lower().lstrip(".")
    target = Path(folder).resolve()
    _save.prepare(target / f"x{ext}", csv_format, None)
    target.mkdir(parents=True, exist_ok=True)

    rows: list[tuple[str, str, int, str, str]] = []
    down = 0
    for i, (name, sdmx, empty) in enumerate(wanted, 1):
        path = target / f"{name}{ext}"
        status, n, error = "failed", 0, ""
        if down >= _GIVE_UP:
            status = "not tried"
        elif path.exists() and not overwrite:
            status = "skipped"
        elif empty:
            status = "no data"
        else:
            try:
                df = get(name, **({"lang": lang} if sdmx else {}))
                down = 0
                n = len(df)
                status = "saved" if n else "no data"
                if n:
                    _save_whole(df, path, csv_format)
            except TuikAuthError:
                raise
            except (TuikError, ValueError, OSError) as exc:
                status, n, error = "failed", 0, str(exc)
                down = down + 1 if isinstance(exc, TuikConnectionError) else 0
        there = status in ("saved", "skipped")
        rows.append((name, status, n, str(path) if there else "", error))
        if status != "not tried":
            extra = f" ({n} rows)" if status == "saved" else f": {error}" if error else ""
            print(f"[{i}/{len(wanted)}] {name}: {status}{extra}")
    result = pd.DataFrame(rows, columns=COLUMNS)
    counts = result["status"].value_counts()
    print(", ".join(f"{v} {k}" for k, v in counts.items()) + f" in {target}")
    if down >= _GIVE_UP and "not tried" in counts:
        print("Stopped: TÜİK could not be reached. Run the same call again later.")
    return result
