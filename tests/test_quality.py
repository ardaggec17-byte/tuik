"""Tests for ``tuik.quality()``."""

from __future__ import annotations

import math
import warnings
from pathlib import Path

import pandas as pd
import pytest

import tuik
from sdmx_fixtures import ATIKSU, AtiksuFake
from tuik import _sdmx
from tuik._sdmx import Obs
from tuik._sdmx_struct import Dimension, Structure
from tuik._sdmx_tidy import tidy
from tuik.quality import COLUMNS, findings

SEX = Dimension("SEX", "Cinsiyet", {"_T": "Toplam", "M": "Erkek", "F": "Kadın"})
YEARS = [str(y) for y in range(2015, 2025)]


def _find(data: dict[str, dict[str, float]], status: str = "") -> pd.DataFrame:
    series: list[tuple[dict[str, str], list[Obs]]] = [
        (
            {"SEX": code},
            [(p, v, {"OBS_STATUS": status} if math.isnan(v) else {}) for p, v in obs.items()],
        )
        for code, obs in data.items()
    ]
    struct = Structure([SEX], {"OBS_STATUS": {"C": "Gizli"}}, "T")
    return findings(tidy(series, struct), struct)


def _full(start: float) -> dict[str, float]:
    return {y: start + i for i, y in enumerate(YEARS)}


def test_clean_table_has_no_findings() -> None:
    found = _find({"M": _full(1), "F": _full(2)})
    assert found.empty and list(found.columns) == COLUMNS


def test_missing_value_with_its_status() -> None:
    found = _find({"M": {**_full(1), "2018": math.nan}, "F": _full(2)}, status="C")
    assert found[["check", "period", "series", "detail"]].values.tolist() == [
        ["missing", "2018", "cinsiyet=Erkek", "Gizli"]
    ]


def test_gap_inside_a_series() -> None:
    male = _full(1)
    del male["2018"], male["2019"]
    found = _find({"M": male, "F": _full(2)})
    assert list(found["check"]) == ["gap", "gap"]
    assert list(found["period"]) == ["2018", "2019"]


def test_period_no_series_has_is_not_a_gap() -> None:
    biennial = {y: 1.0 for y in YEARS[::2]}
    assert _find({"M": biennial, "F": biennial}).empty


def test_late_start_is_not_a_finding_early_end_is() -> None:
    found = _find({"M": dict(list(_full(1).items())[4:8]), "F": _full(2)})
    assert found[["check", "period", "detail"]].values.tolist() == [
        ["ends_early", "2022", "the table goes on to 2024"]
    ]


def test_annual_and_monthly_rows_are_judged_apart() -> None:
    months = {f"2024-{m:02d}": float(m) for m in range(1, 13)}
    assert _find({"M": months, "F": _full(2)}).empty


def test_sparse_table_gets_one_line() -> None:
    # TÜİK leaves zero cells out of detailed counts: not one finding per cell
    ages = [f"Y{i}" for i in range(40)]
    age = Dimension("AGE", "Yaş", {a: a for a in ages})
    series: list[tuple[dict[str, str], list[Obs]]] = [
        ({"AGE": a}, [(y, 1.0, {}) for j, y in enumerate(YEARS) if (i + j) % 3 or a == "Y0"])
        for i, a in enumerate(ages)
    ]
    found = findings(tidy(series, Structure([age], {}, "T")), Structure([age], {}, "T"))
    assert list(found["check"]) == ["gap"]
    assert found["series"].iloc[0] == "39 of 40 series"
    assert "probably zeros" in found["detail"].iloc[0]


def test_series_without_any_value_is_only_missing() -> None:
    found = _find({"M": {y: math.nan for y in YEARS}, "F": _full(2)})
    assert set(found["check"]) == {"missing"} and len(found) == 10


def test_total_shows_the_sum_of_its_parts() -> None:
    male, female = _full(10), _full(20)
    total = {y: male[y] + female[y] for y in YEARS}
    total["2024"] += 6
    found = _find({"_T": total, "M": male, "F": female})
    row = found.iloc[0]
    assert len(found) == 1
    assert (row["check"], row["period"], row["series"]) == ("total", "2024", "cinsiyet=Toplam")
    assert (row["value"], row["expected"]) == (54.0, 48.0)
    assert row["detail"] == "differs from the sum of its parts by 6 (11.1%)"


def test_empty_table() -> None:
    assert _find({}).empty


@pytest.fixture
def atiksu(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> AtiksuFake:
    f = AtiksuFake()
    monkeypatch.setattr(_sdmx, "_CLIENT", f)
    return f


def test_wastewater_report(atiksu: AtiksuFake, capsys: pytest.CaptureFixture[str]) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # the report replaces the download's warning
        report = tuik.quality(ATIKSU)
    wrong = report[report["check"] == "total"]
    assert "2002" in set(wrong["period"])
    assert (wrong["value"] != wrong["expected"]).all()
    summary = report.attrs["summary"]
    table = tuik.get(ATIKSU)
    assert summary["rows"] == len(table)
    assert summary["checks"]["total"] == len(wrong)
    assert summary["missing_share"] == pytest.approx(table["value"].isna().mean())
    assert sum(summary["statuses"].values()) == (table["status"] != "").sum()
    out = capsys.readouterr().out
    assert ATIKSU in out and "total" in out
    assert len(atiksu.data_calls) == 1


def test_filters_years_and_language(atiksu: AtiksuFake) -> None:
    report = tuik.quality(ATIKSU, filters={"receiving_bodies": "Sea"}, lang="en", start=2010)
    assert report.attrs["filters"] == {"ALICI_ORTAM": ["1"]}
    assert report.attrs["summary"]["periods"][0] >= "2010"
    assert not (report["check"] == "total").any()


def test_catalog_dataset_is_refused(atiksu: AtiksuFake) -> None:
    with pytest.raises(ValueError, match="Unknown SDMX table 'inflation'"):
        tuik.quality("inflation")
    assert atiksu.data_calls == []
