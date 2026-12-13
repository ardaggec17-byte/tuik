import sys
from pathlib import Path

import pandas as pd
import pytest

from tuik._save import prepare, write


def _frame() -> pd.DataFrame:
    df = pd.DataFrame(
        {
            "year": pd.array([2023, 2024], dtype="Int64"),
            "province": pd.array(["İzmir", pd.NA], dtype="string"),
            "count": pd.array([1, pd.NA], dtype="Int64"),
            "rate": pd.array([29.77, 1.5], dtype="Float64"),
            "date": pd.to_datetime(["2023-01-01", "2024-02-01"]),
        }
    )
    df.attrs = {
        "source": "TÜİK – Test",
        "source_url": "https://nip.tuik.gov.tr/?value=X",
        "retrieved_at": "2026-12-09T10:00:00+00:00",
        "tuik_version": "0.6.0",
    }
    return df


def _save(df: pd.DataFrame, path: Path, csv_format: str = "excel") -> None:
    plan = prepare(path, csv_format, None)
    assert plan is not None
    write(df, plan)


def test_none_means_no_plan() -> None:
    assert prepare(None, "excel", None) is None


def test_csv_excel_default(tmp_path: Path) -> None:
    path = tmp_path / "a.csv"
    _save(_frame(), path)
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    back = pd.read_csv(path, sep=";", decimal=",", encoding="utf-8-sig")
    assert back["rate"].tolist() == [29.77, 1.5]
    assert back["province"].iloc[0] == "İzmir"


def test_csv_international(tmp_path: Path) -> None:
    path = tmp_path / "a.csv"
    _save(_frame(), path, "international")
    assert not path.read_bytes().startswith(b"\xef\xbb\xbf")
    back = pd.read_csv(path)
    assert back["rate"].tolist() == [29.77, 1.5]


def test_bad_csv_format(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="excel.*international"):
        prepare(tmp_path / "a.csv", "tsv", None)


def test_xlsx_has_source_sheet(tmp_path: Path) -> None:
    pytest.importorskip("openpyxl")
    path = tmp_path / "a.xlsx"
    _save(_frame(), path)
    sheets = pd.read_excel(path, sheet_name=None, header=None)
    assert list(sheets) == ["Veri", "Kaynak"]
    source = sheets["Kaynak"]
    labels = source[0].tolist()
    assert labels == ["Kaynak", "Adres", "Erişim tarihi", "tuik sürümü", "Atıf"]
    assert source.iloc[0, 1] == "TÜİK – Test"
    assert source.iloc[2, 1] == "2026-12-09"
    data = pd.read_excel(path, sheet_name="Veri")
    assert data["province"].iloc[0] == "İzmir"


def test_dta_turkish_and_na(tmp_path: Path) -> None:
    path = tmp_path / "a.dta"
    _save(_frame(), path)
    back = pd.read_stata(path)
    assert back["province"].tolist() == ["İzmir", ""]
    assert back["count"].iloc[0] == 1
    assert pd.isna(back["count"].iloc[1])
    assert back["date"].iloc[1] == pd.Timestamp("2024-02-01")


def test_sav_turkish_and_na(tmp_path: Path) -> None:
    pyreadstat = pytest.importorskip("pyreadstat")
    path = tmp_path / "a.sav"
    _save(_frame(), path)
    back, _meta = pyreadstat.read_sav(str(path))
    assert back["province"].tolist() == ["İzmir", ""]
    assert back["count"].iloc[0] == 1
    assert pd.isna(back["count"].iloc[1])


def test_parquet(tmp_path: Path) -> None:
    pytest.importorskip("pyarrow")
    path = tmp_path / "a.parquet"
    _save(_frame(), path)
    back = pd.read_parquet(path)
    assert back["province"].iloc[0] == "İzmir"
    assert back["count"].dtype == "Int64"


def test_unknown_extension(tmp_path: Path) -> None:
    with pytest.raises(
        ValueError, match=r"Unsupported file type '\.txt'\. Supported: \.csv, \.xlsx"
    ):
        prepare(tmp_path / "a.txt", "excel", None)


def test_restricted_formats(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=r"Supported: \.geojson, \.gpkg"):
        prepare(tmp_path / "a.xlsx", "excel", frozenset({".gpkg", ".geojson"}))


def test_missing_extra_message(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "openpyxl", None)
    with pytest.raises(
        ImportError, match=r'Saving \.xlsx needs openpyxl: pip install "tuik\[excel\]"'
    ):
        prepare(tmp_path / "a.xlsx", "excel", None)


def test_saved_and_overwrite_messages(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "a.csv"
    _save(_frame(), path)
    out = capsys.readouterr().out
    assert f"Kaydedildi: {path.resolve()}" in out
    assert "Kaynak: TÜİK – Test." in out
    _save(_frame(), path)
    assert f"Üzerine yazıldı: {path.resolve()}" in capsys.readouterr().out


def test_relative_path_prints_absolute(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    _save(_frame(), Path("rel.csv"))
    assert f"Kaydedildi: {(tmp_path / 'rel.csv').resolve()}" in capsys.readouterr().out


def test_frame_without_source_still_saves(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    df = _frame()
    df.attrs = {}
    _save(df, tmp_path / "a.csv")
    out = capsys.readouterr().out
    assert "Kaydedildi" in out
    assert "Kaynak" not in out


def test_named_index_is_written_as_column(tmp_path: Path) -> None:
    # migration(format="matrix") names rows by origin in the index; saving must keep them
    m = pd.DataFrame({"Adana": [0, 7], "Ankara": [5, 0]}, index=pd.Index(["Adana", "Ankara"]))
    m.index.name = "origin"
    m.columns.name = "destination"
    for ext in (".csv", ".xlsx", ".dta", ".sav", ".parquet"):
        path = tmp_path / f"m{ext}"
        _save(m, path, csv_format="international")
        back = {
            ".csv": lambda p: pd.read_csv(p),
            ".xlsx": lambda p: pd.read_excel(p, sheet_name="Veri"),
            ".dta": lambda p: pd.read_stata(p),
            ".sav": lambda p: pd.read_spss(p),
            ".parquet": lambda p: pd.read_parquet(p),
        }[ext](path)
        assert list(back.columns) == ["origin", "Adana", "Ankara"], ext
        assert list(back["origin"]) == ["Adana", "Ankara"], ext


def test_default_index_not_written(tmp_path: Path) -> None:
    path = tmp_path / "x.csv"
    _save(_frame(), path, csv_format="international")
    assert pd.read_csv(path).columns[0] == "year"
