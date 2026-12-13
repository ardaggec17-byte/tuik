import inspect
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

import tuik
from tuik._entry import data_function

CALLS: list[dict[str, Any]] = []


def _table(year: int | None = None, refresh: bool = False) -> pd.DataFrame:
    CALLS.append({"year": year})
    df = pd.DataFrame({"year": list(range(2018, 2025)), "v": range(7)})
    df.attrs = {"source": "TÜİK – Toy", "source_url": "u", "retrieved_at": "2026-12-09"}
    return df


annual = data_function("annual", "2018 – 2024")(_table)
timeless = data_function(None, "")(_table)
shapes_like = data_function(None, "", frozenset({".gpkg", ".geojson"}))(_table)


@pytest.fixture(autouse=True)
def _reset() -> None:
    CALLS.clear()


def test_range_applied() -> None:
    assert annual(start=2020, end=2021)["year"].tolist() == [2020, 2021]


def test_plain_call_unchanged() -> None:
    assert len(annual()) == 7
    assert annual(year=2020)["year"].tolist() == list(range(2018, 2025))  # toy ignores year


def test_year_and_start_conflict() -> None:
    with pytest.raises(ValueError, match="use either year or start/end, not both"):
        annual(year=2024, start=2020)
    with pytest.raises(ValueError, match="use either year or start/end, not both"):
        annual(2024, end=2020)
    assert CALLS == []


def test_no_time_axis_rejects_range() -> None:
    with pytest.raises(TypeError, match="no time axis"):
        timeless(start=2020)
    assert CALLS == []


def test_bad_range_before_download() -> None:
    with pytest.raises(ValueError):
        annual(start="2020-01")  # a month for annual data
    assert CALLS == []


def test_unknown_extension_before_download(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unsupported file type"):
        annual(save=tmp_path / "a.txt")
    assert CALLS == []


def test_shapes_formats_only(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=r"Supported: \.geojson, \.gpkg"):
        shapes_like(save=tmp_path / "a.xlsx")
    assert CALLS == []


def test_save_writes_filtered(tmp_path: Path) -> None:
    out = annual(start=2023, save=tmp_path / "a.csv")
    back = pd.read_csv(tmp_path / "a.csv", sep=";")
    assert back["year"].tolist() == out["year"].tolist() == [2023, 2024]


def test_entry_marker() -> None:
    assert annual.__tuik_entry__ == {"frequency": "annual", "coverage": "2018 – 2024"}  # type: ignore[attr-defined]


def test_signature_shows_new_params() -> None:
    params = inspect.signature(tuik.population).parameters
    for name in ("province", "year", "refresh", "start", "end", "save", "csv_format"):
        assert name in params
    assert params["start"].kind is inspect.Parameter.KEYWORD_ONLY
    assert params["csv_format"].default == "excel"


def test_collects_stale_marker_kept() -> None:
    assert getattr(tuik.population, "__tuik_collects_stale__", False)


def test_matrix_rejects_range(fake_migration: Any) -> None:
    with pytest.raises(ValueError, match="matrix format needs a single year; use year="):
        tuik.migration(format="matrix", start=2020)
    assert fake_migration.calls == 0


def test_cite_after_range(fake_population: Any) -> None:
    df = tuik.population(start=2020)
    assert df["year"].min() >= 2020
    assert df.attrs["source"]
    assert tuik.cite(df).startswith(df.attrs["source"])


def test_monthly_range_on_inflation_signature() -> None:
    params = inspect.signature(tuik.inflation).parameters
    assert list(params) == ["refresh", "start", "end", "save", "csv_format"]


def test_unwritable_file_still_returns_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # e.g. the .xlsx is still open in Excel on Windows: PermissionError [Errno 13]
    def locked(df: pd.DataFrame, plan: Any) -> None:
        raise PermissionError(13, "Permission denied", str(plan.path))

    monkeypatch.setattr("tuik._save.write", locked)
    with pytest.warns(UserWarning, match="could not be written.*open in Excel"):
        df = annual(start=2020, save=tmp_path / "x.csv")
    assert df["year"].tolist() == [2020, 2021, 2022, 2023, 2024]
