"""``save=``: write a returned table to a file whose type is chosen by its extension."""

from __future__ import annotations

import importlib
import os
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from tuik.cite import cite

TABULAR = (".csv", ".xlsx", ".dta", ".sav", ".parquet")
CSV_FORMATS = ("excel", "international")
_EXTRAS = {
    ".xlsx": ("openpyxl", "excel"),
    ".sav": ("pyreadstat", "spss"),
    ".parquet": ("pyarrow", "parquet"),
}
_GEO_DRIVERS = {".gpkg": "GPKG", ".geojson": "GeoJSON"}


@dataclass(frozen=True)
class SavePlan:
    """A validated save request: absolute path, extension and CSV dialect."""

    path: Path
    ext: str
    csv_format: str


def prepare(
    save: str | os.PathLike[str] | None, csv_format: str, formats: frozenset[str] | None
) -> SavePlan | None:
    """Validate a ``save=`` request before anything is downloaded."""
    if csv_format not in CSV_FORMATS:
        raise ValueError(f"csv_format must be one of {', '.join(CSV_FORMATS)}, not {csv_format!r}")
    if save is None:
        return None
    path = Path(save).resolve()
    ext = path.suffix.lower()
    allowed = sorted(formats) if formats is not None else list(TABULAR)
    if ext not in allowed:
        raise ValueError(f"Unsupported file type {ext!r}. Supported: {', '.join(allowed)}")
    if ext in _EXTRAS:
        module, extra = _EXTRAS[ext]
        try:
            importlib.import_module(module)
        except ImportError:
            raise ImportError(f'Saving {ext} needs {module}: pip install "tuik[{extra}]"') from None
    return SavePlan(path, ext, csv_format)


def _source_lines(df: pd.DataFrame) -> list[tuple[str, str]] | None:
    attrs = df.attrs
    if "source" not in attrs:
        return None
    return [
        ("Kaynak", str(attrs["source"])),
        ("Adres", str(attrs.get("source_url", ""))),
        ("Erişim tarihi", str(attrs.get("retrieved_at", ""))[:10]),
        ("tuik sürümü", str(attrs.get("tuik_version", ""))),
        ("Atıf", cite(df)),
    ]


def _legacy_dtypes(df: pd.DataFrame) -> pd.DataFrame:
    """Nullable pandas dtypes → types Stata and SPSS writers accept."""
    out: pd.DataFrame = df.copy()
    for col in out.columns:
        dtype = out[col].dtype
        if isinstance(dtype, pd.StringDtype) or dtype == object:
            out[col] = out[col].astype(object).where(out[col].notna(), "").astype(str)
        elif pd.api.types.is_extension_array_dtype(dtype) and pd.api.types.is_numeric_dtype(dtype):
            out[col] = out[col].astype("float64")
    return out


def write(df: pd.DataFrame, plan: SavePlan) -> None:
    """Write ``df`` as ``plan`` says and report the absolute path on screen."""
    existed = plan.path.exists()
    write_file(df, plan)
    source = _source_lines(df)
    print(f"{'Overwritten' if existed else 'Saved'}: {plan.path}")
    if source is not None and plan.ext != ".xlsx":
        print(f"Source: {source[-1][1].splitlines()[0]}")


def write_file(df: pd.DataFrame, plan: SavePlan) -> None:
    """Write ``df`` as ``plan`` says."""
    if any(name is not None for name in df.index.names):
        # a named index carries data (e.g. the origin rows of a migration matrix)
        attrs = df.attrs
        df = df.reset_index()
        df.columns.name = None
        df.attrs = attrs
    plan.path.parent.mkdir(parents=True, exist_ok=True)
    ext, path = plan.ext, plan.path
    source = _source_lines(df)
    if ext == ".csv":
        if plan.csv_format == "excel":
            df.to_csv(path, sep=";", decimal=",", encoding="utf-8-sig", index=False)
        else:
            df.to_csv(path, sep=",", decimal=".", encoding="utf-8", index=False)
    elif ext == ".xlsx":
        with pd.ExcelWriter(path, engine="openpyxl") as xl:
            df.to_excel(xl, sheet_name="Veri", index=False)
            if source is not None:
                pd.DataFrame(source).to_excel(xl, sheet_name="Kaynak", index=False, header=False)
    elif ext == ".dta":
        _legacy_dtypes(df).to_stata(path, write_index=False, version=118)
    elif ext == ".sav":
        pyreadstat = importlib.import_module("pyreadstat")
        pyreadstat.write_sav(_legacy_dtypes(df), str(path))
    elif ext == ".parquet":
        df.to_parquet(path, index=False)
    else:
        df.to_file(path, driver=_GEO_DRIVERS[ext])  # type: ignore[operator]
