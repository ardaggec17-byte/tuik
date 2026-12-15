"""Tests for ``tuik.download()``: many tables to files, one after another."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

import tuik
from tuik import _save, bulk
from tuik.errors import TuikAuthError, TuikConnectionError, TuikResponseError

A, B, C = "DF_TARMSAL_ALET", "DF_KUMES_HAYVANCILIK_KULUCKAHANE", "DF_TUFE_SDMX_TT01"
D = "DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1"


class FakeGet:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, object]]] = []
        self.fail: dict[str, Exception] = {}
        self.table = pd.DataFrame({"period": ["2020", "2021"], "value": [1.5, 2.0]})

    def __call__(self, name: str, **kwargs: object) -> pd.DataFrame:
        self.calls.append((name, kwargs))
        if name in self.fail:
            raise self.fail[name]
        return self.table.copy()


@pytest.fixture
def got(monkeypatch: pytest.MonkeyPatch) -> FakeGet:
    f = FakeGet()
    monkeypatch.setattr(bulk, "get", f)
    return f


def test_saves_one_file_per_table(got: FakeGet, tmp_path: Path) -> None:
    result = tuik.download([A.lower(), "inflation"], tmp_path / "veri")
    assert list(result.columns) == ["id", "status", "rows", "file", "error"]
    assert list(result["id"]) == [A, "inflation"]
    assert set(result["status"]) == {"saved"} and list(result["rows"]) == [2, 2]
    assert sorted(p.name for p in (tmp_path / "veri").iterdir()) == [f"{A}.csv", "inflation.csv"]
    assert result["file"].iloc[0] == str(tmp_path / "veri" / f"{A}.csv")
    text = (tmp_path / "veri" / f"{A}.csv").read_text(encoding="utf-8-sig")
    assert text.splitlines()[1] == "2020;1,5"
    assert got.calls == [(A, {"lang": "tr"}), ("inflation", {})]


def test_second_run_downloads_only_what_is_missing(got: FakeGet, tmp_path: Path) -> None:
    got.fail[B] = TuikResponseError("HTTP 400")
    first = tuik.download([A, B, C], tmp_path)
    assert list(first["status"]) == ["saved", "failed", "saved"]
    assert first["error"].iloc[1] == "HTTP 400"
    got.fail.clear()
    got.calls.clear()
    second = tuik.download([A, B, C], tmp_path)
    assert list(second["status"]) == ["skipped", "saved", "skipped"]
    assert [name for name, _ in got.calls] == [B]


def test_overwrite_downloads_again(got: FakeGet, tmp_path: Path) -> None:
    tuik.download(A, tmp_path)
    assert list(tuik.download(A, tmp_path, overwrite=True)["status"]) == ["saved"]
    assert len(got.calls) == 2


def test_unknown_id_stops_before_any_download(got: FakeGet, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="DF_YOK_BOYLE"):
        tuik.download([A, "DF_YOK_BOYLE"], tmp_path / "x")
    with pytest.raises(ValueError, match="Unsupported file type"):
        tuik.download([A], tmp_path / "x", format="pdf")
    with pytest.raises(ValueError, match="no tables"):
        tuik.download([], tmp_path / "x")
    assert got.calls == [] and not (tmp_path / "x").exists()


def test_boundaries_are_refused(got: FakeGet, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="province_shapes"):
        tuik.download(["province_shapes"], tmp_path)


def test_table_without_data(got: FakeGet, tmp_path: Path) -> None:
    got.table = got.table.head(0)
    result = tuik.download(["DF_UGOC_T1", A], tmp_path)
    assert list(result["status"]) == ["no data", "no data"]
    assert [name for name, _ in got.calls] == [A]  # known to be empty: not asked for
    assert list(tmp_path.iterdir()) == []


def test_bad_key_stops(got: FakeGet, tmp_path: Path) -> None:
    got.fail[A] = TuikAuthError("no key")
    with pytest.raises(TuikAuthError):
        tuik.download([A, B], tmp_path)
    assert len(got.calls) == 1


def test_three_connection_failures_in_a_row_stop(got: FakeGet, tmp_path: Path) -> None:
    got.fail = {t: TuikConnectionError("down") for t in (A, B, C)}
    result = tuik.download([A, B, C, D], tmp_path)
    assert list(result["status"]) == ["failed", "failed", "failed", "not tried"]
    assert len(got.calls) == 3


def test_failures_apart_do_not_stop(got: FakeGet, tmp_path: Path) -> None:
    got.fail = {t: TuikConnectionError("down") for t in (A, B, D)}
    result = tuik.download([A, B, C, D], tmp_path)
    assert list(result["status"]) == ["failed", "failed", "saved", "failed"]


@pytest.mark.parametrize("error", [OSError("disk full"), KeyboardInterrupt()])
def test_interrupted_write_leaves_no_file(
    got: FakeGet, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: BaseException
) -> None:
    def half(df: pd.DataFrame, plan: _save.SavePlan) -> None:
        plan.path.write_text("half", encoding="utf-8")
        raise error

    monkeypatch.setattr(_save, "write_file", half)
    if isinstance(error, KeyboardInterrupt):
        with pytest.raises(KeyboardInterrupt):
            tuik.download(A, tmp_path)
    else:
        assert tuik.download(A, tmp_path)["error"].iloc[0] == "disk full"
    assert list(tmp_path.iterdir()) == []


def test_repeated_ids_once(got: FakeGet, tmp_path: Path) -> None:
    assert len(tuik.download([A, A.lower()], tmp_path)) == 1


def test_excel_and_language(got: FakeGet, tmp_path: Path) -> None:
    tuik.download(A, tmp_path, format="xlsx", lang="en")
    assert got.calls == [(A, {"lang": "en"})]
    assert len(pd.read_excel(tmp_path / f"{A}.xlsx")) == 2
