"""Tests for ``tuik.sdmx_info()``: what an SDMX table holds, before downloading it."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

import tuik
from sdmx_fixtures import ATIKSU, AtiksuFake
from tuik import _sdmx, sdmx_tables


@pytest.fixture
def atiksu(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> AtiksuFake:
    f = AtiksuFake()
    monkeypatch.setattr(_sdmx, "_CLIENT", f)
    return f


def _info(**kw: object) -> pd.DataFrame:
    return tuik.sdmx_info(ATIKSU, **kw)  # type: ignore[arg-type]


def test_info_lists_used_codes_only(atiksu: AtiksuFake) -> None:
    info = _info()
    assert list(info.columns) == [
        "column",
        "dimension",
        "dimension_name",
        "code",
        "label",
        "is_total",
    ]
    sea = info[info["dimension"] == "ALICI_ORTAM"]
    assert list(sea["code"]) == ["_O", "_T", "1", "2", "3", "4", "6"]
    assert {"Deniz", "Toplam"} <= set(sea["label"])
    assert "9" not in set(sea["code"])  # Atık Barajı: in the code list, not in the table
    assert set(sea["column"]) == {"alici_ortam"}
    assert set(sea["dimension_name"]) == {"Alıcı Ortam"}


def test_info_marks_totals(atiksu: AtiksuFake) -> None:
    info = _info().set_index(["dimension", "code"])
    assert info.loc[("ALICI_ORTAM", "_T"), "is_total"]
    assert not info.loc[("ALICI_ORTAM", "1"), "is_total"]
    assert info["is_total"].dtype == bool


def test_info_english(atiksu: AtiksuFake) -> None:
    info = _info(lang="en")
    sea = info[(info["dimension"] == "ALICI_ORTAM") & (info["code"] == "1")].iloc[0]
    assert sea["column"] == "receiving_bodies"
    assert sea["label"] == "Sea"
    assert sea["dimension_name"] == "Receiving Bodies"


def test_info_lists_constant_dimensions(atiksu: AtiksuFake) -> None:
    info = _info()
    area = info[info["dimension"] == "REF_AREA"]
    assert list(area["code"]) == ["TR"] and not area["is_total"].any()
    assert info.attrs["constant"]["cografi_kapsam"] == "Türkiye"
    assert "alici_ortam" not in info.attrs["constant"]


def test_info_attrs(atiksu: AtiksuFake) -> None:
    attrs = _info().attrs
    assert attrs["version"] == "1.0"
    assert attrs["dsd"] == "DSD_SU_ATIKSU_ISTATISTIKLERI"
    assert attrs["periods"] == ("1994-01-01", "2024-12-31")
    assert attrs["codes_checked"] is True
    assert attrs["title_tr"] and attrs["title_en"]
    assert "availableconstraint" in attrs["source_url"]


def test_info_makes_no_data_request(atiksu: AtiksuFake) -> None:
    _info()
    _info()
    assert atiksu.data_calls == []
    assert atiksu.constraint_calls == 1  # cached


def test_info_no_data_table_raises_without_request(atiksu: AtiksuFake) -> None:
    cat = tuik._sdmx_catalog.sdmx_catalog()
    no_data = str(cat.loc[cat["no_data"], "id"].iloc[0])
    with pytest.raises(ValueError, match="no data"):
        tuik.sdmx_info(no_data)
    assert atiksu.constraint_calls == 0


def test_info_invalid_lang(atiksu: AtiksuFake) -> None:
    with pytest.raises(ValueError, match="lang"):
        _info(lang="de")


def test_info_prints_runnable_example(
    atiksu: AtiksuFake, capsys: pytest.CaptureFixture[str]
) -> None:
    _info()
    out = capsys.readouterr().out
    assert f'tuik.get("{ATIKSU}", filters={{"alici_ortam": "Deniz"}})' in out
    assert "1994" in out and "2024" in out


def test_info_without_constraint_shows_all_codes(
    atiksu: AtiksuFake, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing(dataflow: str, version: str) -> str:
        raise _sdmx.NotFound("HTTP 404 from u")

    monkeypatch.setattr(atiksu, "fetch_constraint", missing)
    with pytest.warns(UserWarning, match="not confirmed"):
        info = _info()
    assert "9" in set(info.loc[info["dimension"] == "ALICI_ORTAM", "code"])
    assert info.attrs["codes_checked"] is False


def test_filters_without_constraint_filter_locally(
    atiksu: AtiksuFake, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing(dataflow: str, version: str) -> str:
        raise _sdmx.NotFound("HTTP 404 from u")

    monkeypatch.setattr(atiksu, "fetch_constraint", missing)
    with pytest.warns(UserWarning, match="whole table"):
        df = tuik.sdmx_table(ATIKSU, filters={"alici_ortam": "Deniz"})
    assert atiksu.data_calls[-1][1] == "all"
    assert df.attrs["constant"]["alici_ortam"] == "Deniz"


def test_info_exported() -> None:
    assert tuik.sdmx_info is sdmx_tables.sdmx_info
    assert "sdmx_info" in tuik.__all__
