"""Tests for SDMX filters (``tuik._sdmx_filter``).

``fixtures/sdmx_constraint/atiksu.xml`` is TÜİK's ``availableconstraint`` answer for
DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1 1.0, recorded unchanged on 2026-12-14.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tuik import _sdmx, _sdmx_filter
from tuik._sdmx import Obs
from tuik._sdmx_filter import MAX_URL, available, narrow, parse_constraint, resolve, series_key
from tuik._sdmx_struct import Dimension, Structure, parse_structure
from tuik._sdmx_tidy import tidy
from tuik.errors import TuikResponseError

FIX = Path(__file__).parent / "fixtures"
FLOW = "DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1"


def _constraint_xml() -> str:
    return (FIX / "sdmx_constraint" / "atiksu.xml").read_text(encoding="utf-8")


class CountingClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def fetch_constraint(self, dataflow: str, version: str) -> str:
        self.calls.append((dataflow, version))
        return _constraint_xml()


def test_parse_constraint_codes() -> None:
    codes, _ = parse_constraint(_constraint_xml(), "u")
    assert codes["ALICI_ORTAM"] == ["_O", "_T", "1", "2", "3", "4", "6"]
    assert codes["UNIT_MEASURE"] == ["BM3", "PT"]
    assert codes["REF_AREA"] == ["TR"]
    assert "TIME_PERIOD" not in codes


def test_parse_constraint_time_range() -> None:
    _, periods = parse_constraint(_constraint_xml(), "u")
    assert periods == ("1994-01-01", "2024-12-31")


def test_available_is_cached(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = CountingClient()
    monkeypatch.setattr(_sdmx, "_CLIENT", fake)
    first = available(FLOW, "1.0")
    assert available(FLOW, "1.0") == first
    assert fake.calls == [(FLOW, "1.0")]
    available(FLOW, "1.0", refresh=True)
    assert len(fake.calls) == 2


def test_constraint_rejects_doctype() -> None:
    with pytest.raises(TuikResponseError, match="DOCTYPE"):
        parse_constraint('<!DOCTYPE x [<!ENTITY a "b">]><x/>', "u")


def test_constraint_rejects_wrong_root() -> None:
    with pytest.raises(TuikResponseError, match="ContentConstraint"):
        parse_constraint("<x/>", "u")


def test_fetch_constraint_url(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _sdmx.SdmxClient(min_interval=0, backoff=(0, 0, 0, 0))
    seen: list[tuple[str, str]] = []
    monkeypatch.setattr(client, "_get", lambda url, accept: seen.append((url, accept)) or "x")
    assert client.fetch_constraint(FLOW, "1.0") == "x"
    assert seen == [
        (
            f"https://nsiws.tuik.gov.tr/rest/availableconstraint/TR,{FLOW},1.0/all/all/all",
            "application/xml",
        )
    ]
    assert _sdmx_filter.CACHE_DAYS == 7


# --- resolving filters, building the key, narrowing a frame ---------------------

REG = FIX / "sdmx_regression"


def _struct(case: str = "atiksu") -> Structure:
    return parse_structure((REG / f"{case}.dsd.xml").read_text(encoding="utf-8"), "u")


def _series(case: str = "atiksu") -> list[tuple[dict[str, str], list[Obs]]]:
    return _sdmx.parse_any((REG / f"{case}.data.xml").read_text(encoding="utf-8"), "u")


def _used() -> dict[str, list[str]]:
    return parse_constraint(_constraint_xml(), "u")[0]


def _resolve(filters: dict[str, object]) -> dict[str, list[str]]:
    return resolve(filters, _struct(), _used(), FLOW)


def test_resolve_by_label_code_and_dimension_id() -> None:
    chosen = _resolve({"alici_ortam": ["Deniz", "3"], "UNIT_MEASURE": "pt"})
    assert chosen == {"ALICI_ORTAM": ["1", "3"], "UNIT_MEASURE": ["PT"]}


def test_resolve_english_key_and_label() -> None:
    assert _resolve({"receiving_bodies": "Sea"}) == {"ALICI_ORTAM": ["1"]}
    assert _resolve({"Unit of measure": "Percent"}) == {"UNIT_MEASURE": ["PT"]}


def test_resolve_folds_turkish_letters_case_and_ints() -> None:
    assert _resolve({"ALICI ORTAM": "DENİZ"}) == {"ALICI_ORTAM": ["1"]}
    assert _resolve({"alici_ortam": 1}) == {"ALICI_ORTAM": ["1"]}
    assert _resolve({"Arıtma Durumu": "arıtılmayan"}) == {"ARITMA_DURUM": ["2"]}


def test_resolve_whole_floats_are_codes() -> None:
    # pandas turns a column of codes with a gap into floats: 1 becomes 1.0
    assert _resolve({"alici_ortam": 1.0}) == {"ALICI_ORTAM": ["1"]}
    assert _resolve({"alici_ortam": [np.float64(1), np.float32(3)]}) == {"ALICI_ORTAM": ["1", "3"]}
    for bad in (1.5, float("nan")):
        with pytest.raises(ValueError, match="no code or label"):
            _resolve({"alici_ortam": bad})


def test_code_written_like_a_float_wins() -> None:
    struct = Structure([Dimension("X", "İks", {"1": "Bir", "1.0": "Sürüm"})], {}, "T")
    assert resolve({"iks": 1.0}, struct, {"X": ["1", "1.0"]}, "DF_T") == {"X": ["1.0"]}


def test_resolve_nothing() -> None:
    assert _resolve({}) == {}
    assert resolve(None, _struct(), _used(), FLOW) == {}


def test_code_wins_over_label() -> None:
    dim = Dimension("X", "İks", {"1": "2", "2": "Bir"})
    struct = Structure([dim], {}, "T")
    assert resolve({"iks": "2"}, struct, {"X": ["1", "2"]}, "DF_T") == {"X": ["2"]}


def test_unknown_column_suggests() -> None:
    with pytest.raises(ValueError, match="alici_ortam") as err:
        _resolve({"alici_ortm": "Deniz"})
    assert f'tuik.sdmx_info("{FLOW}")' in str(err.value)


def test_value_not_in_table_suggests() -> None:
    with pytest.raises(ValueError, match="Deniz"):
        _resolve({"alici_ortam": "Denizz"})
    with pytest.raises(ValueError, match="not in this table"):
        _resolve({"alici_ortam": "9"})  # Atık Barajı: in TÜİK's code list only


def test_ambiguous_label_lists_codes() -> None:
    dim = Dimension("X", "İks", {"A": "Toplam", "B": "Toplam", "C": "Diğer"})
    struct = Structure([dim], {}, "T")
    with pytest.raises(ValueError, match="A, B"):
        resolve({"iks": "toplam"}, struct, {"X": ["A", "B", "C"]}, "DF_T")


def test_constant_dimension_filter_is_accepted() -> None:
    assert _resolve({"cografi_kapsam": "Türkiye"}) == {"REF_AREA": ["TR"]}


def test_series_key_fills_unfiltered_dimensions() -> None:
    struct, used = _struct(), _used()
    full = series_key(struct, used, {}).split(".")
    assert len(full) == len(struct.dimensions) == 17
    assert all(full)
    assert full[6] == "_O+_T+1+2+3+4+6" and full[15] == "BM3+PT"
    key = series_key(struct, used, {"ALICI_ORTAM": ["1", "3"], "UNIT_MEASURE": ["PT"]})
    parts = key.split(".")
    assert parts[6] == "1+3" and parts[15] == "PT" and parts[9] == "_T+1+2"
    assert all(parts)
    assert MAX_URL == 4000


def _matching(
    series: list[tuple[dict[str, str], list[Obs]]], chosen: dict[str, list[str]]
) -> list[tuple[dict[str, str], list[Obs]]]:
    return [(k, o) for k, o in series if all(k.get(d) in c for d, c in chosen.items())]


@pytest.mark.parametrize("lang", ["tr", "en"])
@pytest.mark.parametrize(
    "chosen",
    [
        {"ALICI_ORTAM": ["1"], "UNIT_MEASURE": ["PT"]},
        {"ALICI_ORTAM": ["1", "3"]},
        {"ARITMA_DURUM": ["1", "2"], "UNIT_MEASURE": ["BM3"]},
        {"REF_AREA": ["TR"]},
    ],
)
def test_narrow_matches_tidy_of_selected_series(chosen: dict[str, list[str]], lang: str) -> None:
    struct, series = _struct(), _series()
    got = narrow(tidy(series, struct, lang), struct, chosen, lang)
    want = tidy(_matching(series, chosen), struct, lang)
    pd.testing.assert_frame_equal(got, want)
    assert got.attrs == want.attrs


def test_narrow_country_without_regions_is_not_total() -> None:
    struct, series = _struct("olum_ibbs"), _series("olum_ibbs")
    df = tidy(series, struct)
    assert df.loc[df["cografi_kapsam_code"] == "TR", "is_total"].all()
    got = narrow(df, struct, {"REF_AREA": ["TR"]}, "tr")
    # Türkiye alone is no longer a total of regions; only other totals remain.
    assert got["is_total"].sum() < df.loc[df["cografi_kapsam_code"] == "TR", "is_total"].sum()
    want = tidy(_matching(series, {"REF_AREA": ["TR"]}), struct)
    pd.testing.assert_frame_equal(got, want)
    assert got.attrs["constant"]["cografi_kapsam"] == "Türkiye"
    assert "cografi_kapsam" not in got.columns
