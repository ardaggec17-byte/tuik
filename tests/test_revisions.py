"""Tests for ``tuik.revisions()``: values TÜİK changes between two downloads."""

from __future__ import annotations

import json
import math
import re
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

import tuik
from sdmx_fixtures import ATIKSU, REG, AtiksuFake
from tuik import _cache, _sdmx
from tuik._revisions import compare
from tuik._sdmx import Obs
from tuik._sdmx_struct import Dimension, Structure
from tuik._sdmx_tidy import tidy
from tuik.errors import TuikConnectionError

pytestmark = pytest.mark.filterwarnings("ignore::tuik.TuikDataWarning")

SEX = Dimension("SEX", "Cinsiyet", {"_T": "Toplam", "M": "Erkek", "F": "Kadın"})
UNIT = Dimension("UNIT", "Birim", {"A": "2015=100", "B": "2025=100"})


def _tidy(data: dict[str, dict[str, float]], unit: str = "A") -> pd.DataFrame:
    series: list[tuple[dict[str, str], list[Obs]]] = [
        ({"SEX": code, "UNIT": unit}, [(p, v, {}) for p, v in obs.items()])
        for code, obs in data.items()
    ]
    return tidy(series, Structure([SEX, UNIT], {}, "T"))


OLD = {"M": {"2022": 1.0, "2023": 2.0}, "F": {"2022": 3.0, "2023": 4.0}}


def _rows(old: pd.DataFrame, new: pd.DataFrame) -> list[tuple[str, str, str]]:
    found = compare(old, new)
    assert found is not None
    return list(zip(found["change"], found["period"], found["cinsiyet"]))


def test_same_tables_have_no_revisions() -> None:
    nearly = {"M": {"2022": 1.0 + 1e-12, "2023": 2.0}, "F": OLD["F"]}
    assert _rows(_tidy(OLD), _tidy(nearly)) == []


def test_revised_removed_and_added() -> None:
    new = {"M": {"2021": 0.5, "2022": 1.5}, "F": {"2022": 3.0, "2023": math.nan}}
    old, now = _tidy(OLD), _tidy(new)
    assert sorted(_rows(old, now)) == [
        ("added", "2021", "Erkek"),
        ("removed", "2023", "Erkek"),
        ("removed", "2023", "Kadın"),
        ("revised", "2022", "Erkek"),
    ]
    found = compare(old, now)
    assert found is not None
    row = found[found["change"] == "revised"].iloc[0]
    assert (row["old"], row["new"], row["difference"]) == (1.0, 1.5, 0.5)


def test_newer_periods_are_not_revisions() -> None:
    new = {k: {**v, "2024": 9.0} for k, v in OLD.items()}
    assert _rows(_tidy(OLD), _tidy(new)) == []


def test_new_monthly_period_next_to_annual_rows() -> None:
    old = {"M": {"2024": 1.0, "2023-11": 1.0}, "F": OLD["F"]}
    new = {"M": {**old["M"], "2023-12": 2.0}, "F": OLD["F"]}
    assert _rows(_tidy(old), _tidy(new)) == []  # newer than the last month before


def test_new_category_is_matched_through_the_constant() -> None:
    old = _tidy({"M": {"2022": 1.0, "2023": 2.0}})  # one sex: no column for it
    found = compare(old, _tidy({"M": {"2022": 1.0, "2023": 5.0}, "F": OLD["F"]}))
    assert found is not None
    assert sorted(zip(found["change"], found["period"], found["cinsiyet"])) == [
        ("added", "2022", "Kadın"),
        ("added", "2023", "Kadın"),
        ("revised", "2023", "Erkek"),
    ]


def test_changed_constant_cannot_be_compared() -> None:
    assert compare(_tidy(OLD, "A"), _tidy(OLD, "B")) is None  # e.g. a new base year


# --- through the cache, on the wastewater table ------------------------------------


class Revised(AtiksuFake):
    """TÜİK after it corrected the 2002 share of the sea (74.8 → 35.5)."""

    corrected = False

    def fetch_data(self, *args: object, **kwargs: object) -> str:
        xml = super().fetch_data(*args, **kwargs)  # type: ignore[arg-type]
        return re.sub(r'value="74\.8"', 'value="35.5"', xml) if self.corrected else xml


@pytest.fixture
def server(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> Revised:
    f = Revised()
    monkeypatch.setattr(_sdmx, "_CLIENT", f)
    assert 'value="74.8"' in (REG / "atiksu.data.xml").read_text(encoding="utf-8")
    return f


def _age(days: int) -> None:
    for path in _cache.cache_dir().glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        when = datetime.now(timezone.utc) - timedelta(days=days)
        data["retrieved_at"] = when.isoformat()
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def test_first_call_keeps_a_copy(server: Revised, capsys: pytest.CaptureFixture[str]) -> None:
    found = tuik.revisions(ATIKSU)
    assert found.empty
    assert list(found.columns[:3]) == ["change", "period", "date"]
    assert "first copy" in capsys.readouterr().out
    assert len(server.data_calls) == 1


def test_changed_value_is_found_once(server: Revised, capsys: pytest.CaptureFixture[str]) -> None:
    tuik.get(ATIKSU)
    _age(2)
    server.corrected = True
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        warnings.simplefilter("ignore", tuik.TuikDataWarning)
        found = tuik.revisions(ATIKSU)
    assert len(found) == 1
    row = found.iloc[0]
    assert (row["change"], row["period"], row["alici_ortam"]) == ("revised", "2002", "Deniz")
    assert (row["old"], row["new"]) == (74.8, 35.5)
    assert row["old_retrieved"] < row["new_retrieved"]
    assert "1 revised" in capsys.readouterr().out
    again = tuik.revisions(ATIKSU)  # the copy is from today: no new download
    pd.testing.assert_frame_equal(found, again)
    assert len(server.data_calls) == 2
    pd.testing.assert_frame_equal(found, tuik.revisions(ATIKSU, refresh=True))


def test_log_keeps_earlier_revisions(server: Revised) -> None:
    tuik.get(ATIKSU)
    server.corrected = True
    tuik.revisions(ATIKSU, refresh=True)
    server.corrected = False
    found = tuik.revisions(ATIKSU, refresh=True)
    assert list(found["new"]) == [35.5, 74.8]


def test_ordinary_download_says_values_changed(server: Revised) -> None:
    tuik.get(ATIKSU)
    server.corrected = True
    with pytest.warns(UserWarning, match=r"TÜİK changed 1 value .*tuik\.revisions\("):
        tuik.get(ATIKSU, refresh=True)


def test_filters_have_their_own_log(server: Revised) -> None:
    sea = {"alici_ortam": "Deniz"}
    tuik.get(ATIKSU, filters=sea)
    tuik.get(ATIKSU, filters={"alici_ortam": "Akarsu"})
    server.corrected = True
    assert len(tuik.revisions(ATIKSU, filters=sea, refresh=True)) == 1
    assert tuik.revisions(ATIKSU, filters={"alici_ortam": "Akarsu"}, refresh=True).empty


def test_year_requests_are_not_compared(server: Revised) -> None:
    tuik.get(ATIKSU, start=2000)
    server.corrected = True
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        warnings.simplefilter("ignore", tuik.TuikDataWarning)
        tuik.get(ATIKSU, start=2000, refresh=True)


def test_offline_returns_the_log(server: Revised) -> None:
    tuik.get(ATIKSU)
    server.corrected = True
    found = tuik.revisions(ATIKSU, refresh=True)
    _age(40)
    server.offline = True
    with pytest.warns(UserWarning, match="using cached data from"):
        again = tuik.revisions(ATIKSU)
    pd.testing.assert_frame_equal(found, again)


def test_offline_without_a_copy_raises(server: Revised) -> None:
    server.offline = True
    with pytest.raises(TuikConnectionError):
        tuik.revisions(ATIKSU)


def test_warning_of_a_filtered_table_names_its_own_log(server: Revised) -> None:
    sea = {"alici_ortam": "Deniz"}
    tuik.get(ATIKSU, filters=sea)
    server.corrected = True
    with pytest.warns(UserWarning, match=r"tuik\.revisions\(.*the same filters= and lang="):
        tuik.get(ATIKSU, filters=sea, refresh=True)
