"""Tests for the SDMX-ML Generic parser and series selection."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from sdmx_fixtures import make_generic
from tuik._sdmx import parse_generic, select
from tuik.errors import TuikResponseError

URL = "https://nsiws.tuik.gov.tr/rest/data/TR,DF_X,1.0/all"


def _key(**kw: str) -> dict[str, str]:
    return {"REF_AREA": "TR", "FREQ": "M", "YAYIM_DONEMI": "2026_01", **kw}


def test_parse_roundtrip() -> None:
    series = [
        (_key(DEGISIM="1"), {"2005-01": "1.5", "2005-02": "2"}),
        (_key(DEGISIM="2"), {"2005-01": "0.55"}),
    ]
    assert parse_generic(make_generic(series), URL) == series


@pytest.mark.parametrize(
    "payload",
    [
        make_generic([(_key(), {"2005-01": "1"})], doctype=True),
        "not xml at all <",
        make_generic([(_key(), {"2005-01": "1"})], root="StructureSpecificData"),
        make_generic([]),
        make_generic([(_key(), {"2026M01": "1"})]),
    ],
    ids=["doctype", "not-xml", "wrong-root", "no-series", "bad-time"],
)
def test_structural_errors(payload: str) -> None:
    with pytest.raises(TuikResponseError):
        parse_generic(payload, URL)


def test_duplicate_month_rejected() -> None:
    xml = make_generic([(_key(), {"2005-01": "1"})]).replace(
        "</generic:Series>",
        '<generic:Obs><generic:ObsDimension id="TIME_PERIOD" value="2005-01" />'
        '<generic:ObsValue value="2" /></generic:Obs></generic:Series>',
    )
    with pytest.raises(TuikResponseError, match="2005-01"):
        parse_generic(xml, URL)


def test_obs_without_time_rejected() -> None:
    xml = make_generic([(_key(), {"2005-01": "1"})]).replace(
        '<generic:ObsDimension id="TIME_PERIOD" value="2005-01" />', ""
    )
    with pytest.raises(TuikResponseError):
        parse_generic(xml, URL)


def _parsed(series: list) -> list:
    return parse_generic(make_generic(series), URL)


def test_select_fixed_and_vary() -> None:
    series = _parsed(
        [
            (_key(DEGISIM="1", COICOP_2018="0"), {"2005-01": "1"}),
            (_key(DEGISIM="2", COICOP_2018="0"), {"2005-01": "2"}),
            (_key(DEGISIM="1", COICOP_2018="01"), {"2005-01": "99"}),
        ]
    )
    out = select(series, {"REF_AREA": "TR", "COICOP_2018": "0"}, "DEGISIM", URL)
    assert set(out) == {"1", "2"}
    assert out["1"].tolist() == [1.0]
    assert out["1"].index[0] == pd.Timestamp("2005-01-01")
    assert out["1"].index.dtype == "datetime64[ns]"


def test_select_tuple_vary() -> None:
    series = _parsed(
        [
            (_key(G="8", SA="N"), {"2005-01": "10"}),
            (_key(G="8", SA="S"), {"2005-01": "11"}),
        ]
    )
    out = select(series, {}, ("G", "SA"), URL)
    assert out[("8", "S")].tolist() == [11.0]


def test_release_periods_merged_per_month() -> None:
    old = {f"2005-{m:02d}": str(m) for m in range(1, 13)}
    old["2026-01"] = "100"
    series = _parsed(
        [
            (_key(DEGISIM="1", YAYIM_DONEMI="2026_01"), old),
            (_key(DEGISIM="1", YAYIM_DONEMI="2026_02"), {"2026-01": "101", "2026-02": "102"}),
        ]
    )
    s = select(series, {}, "DEGISIM", URL)["1"]
    assert s.index[0] == pd.Timestamp("2005-01-01")
    assert s.index[-1] == pd.Timestamp("2026-02-01")
    assert s[pd.Timestamp("2026-01-01")] == 101.0
    assert s[pd.Timestamp("2005-06-01")] == 6.0
    assert s.index.is_monotonic_increasing


def test_bad_release_period_rejected() -> None:
    series = _parsed([(_key(DEGISIM="1", YAYIM_DONEMI="2026-02"), {"2005-01": "1"})])
    with pytest.raises(TuikResponseError, match="2026-02"):
        select(series, {}, "DEGISIM", URL)


def test_float_artifact_rounded() -> None:
    series = _parsed([(_key(DEGISIM="8"), {"2005-01": "47.89999999999999"})])
    assert select(series, {}, "DEGISIM", URL)["8"].iloc[0] == 47.9


def test_missing_values_nan() -> None:
    series = _parsed([(_key(DEGISIM="1"), {"2005-01": None, "2005-02": "", "2005-03": "NaN"})])
    s = select(series, {}, "DEGISIM", URL)["1"]
    assert len(s) == 3
    assert all(math.isnan(v) for v in s)


def test_unparsable_value_rejected() -> None:
    series = _parsed([(_key(DEGISIM="1"), {"2005-01": "abc"})])
    with pytest.raises(TuikResponseError, match="abc"):
        select(series, {}, "DEGISIM", URL)


def test_duplicate_series_same_release_rejected() -> None:
    series = _parsed(
        [
            (_key(DEGISIM="1"), {"2005-01": "1"}),
            (_key(DEGISIM="1"), {"2005-02": "2"}),
        ]
    )
    with pytest.raises(TuikResponseError, match="twice"):
        select(series, {}, "DEGISIM", URL)
