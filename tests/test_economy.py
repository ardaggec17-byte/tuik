"""Tests for tuik.inflation() and tuik.unemployment() (synthetic SDMX responses)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

import tuik
from sdmx_fixtures import make_generic, months
from tuik import _cache
from tuik._sdmx import KEY_ENV
from tuik.errors import TuikAuthError, TuikConnectionError, TuikDataWarning, TuikResponseError

FAKE_KEY = "sk-test-NOT-REAL-7f3a"
CPI_KEY = "sdmx-tufe-tt10"
CPI_MONTHS = months("2005-01", "2026-11")


def cpi_key(degisim: str, **kw: str) -> dict[str, str]:
    return {
        "REF_AREA": "TR",
        "FREQ": "M",
        "SINIFLAMA_DUZEYI": "TUFE",
        "DEGISIM": degisim,
        "OZEL_KAPSAM_TUFE": "_Z",
        "BASE_PER": "2025",
        "YAYIM_DONEMI": "2026_01",
        "COICOP_1999": "_Z",
        "COICOP_2018": "0",
        "INDICATOR": "F_TFE",
        **kw,
    }


def make_cpi(
    *,
    drop_degisim: str | None = None,
    drop_month: str | None = None,
    override: dict[tuple[str, str], str] | None = None,
) -> str:
    """Index grows 1 % a month; rates are computed from the rounded index."""
    index = [round(3.5 * 1.01**t, 6) for t in range(len(CPI_MONTHS))]
    cols: dict[str, dict[str, str | None]] = {d: {} for d in "12345"}
    for t, m in enumerate(CPI_MONTHS):
        cols["1"][m] = f"{index[t]}"
        cols["2"][m] = f"{round((index[t] / index[t - 1] - 1) * 100, 2) if t else 1.0}"
        cols["3"][m] = "5.0"
        cols["4"][m] = f"{round((index[t] / index[t - 12] - 1) * 100, 2) if t >= 12 else 12.68}"
        cols["5"][m] = "12.68"
    for (d, m), v in (override or {}).items():
        cols[d][m] = v
    series = []
    for d, obs in cols.items():
        if d == drop_degisim:
            continue
        if drop_month:
            obs = {k: v for k, v in obs.items() if k != drop_month}
        series.append((cpi_key(d), obs))
    series.append((cpi_key("1", COICOP_2018="01"), {"2005-01": "999"}))  # a group, not the total
    return make_generic(series)


class FakeSdmx:
    def __init__(self, payloads: dict[str, str]) -> None:
        self.payloads = payloads
        self.calls: list[tuple[str, str]] = []
        self.auth_error = False
        self.offline = False

    def fetch_data(self, dataflow: str, key: str = "all") -> str:
        self.calls.append((dataflow, key))
        if self.auth_error:
            raise TuikAuthError("TÜİK rejected the API key in TUIK_API_KEY.\nmore text")
        if self.offline:
            raise TuikConnectionError("offline")
        return self.payloads[dataflow]


@pytest.fixture
def fake_sdmx(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> FakeSdmx:
    client = FakeSdmx({"DF_TUFE_SDMX_TT10": make_cpi()})
    monkeypatch.setattr("tuik._sdmx._client", lambda: client)
    monkeypatch.setenv(KEY_ENV, FAKE_KEY)
    return client


# --- inflation ---------------------------------------------------------------


def test_columns_dtypes_order(fake_sdmx: FakeSdmx) -> None:
    df = tuik.inflation()
    assert list(df.columns) == [
        "date",
        "cpi",
        "monthly_change",
        "ytd_change",
        "annual_change",
        "annual_avg_change",
    ]
    assert df["date"].dtype == "datetime64[ns]"
    assert all(df[c].dtype == "float64" for c in df.columns[1:])
    assert df["date"].iloc[0] == pd.Timestamp("2005-01-01")
    assert df["date"].iloc[-1] == pd.Timestamp("2026-11-01")
    assert len(df) == len(CPI_MONTHS)
    assert list(df.index) == list(range(len(df)))
    assert df["cpi"].iloc[0] == 3.5  # the COICOP group series is ignored
    assert fake_sdmx.calls == [("DF_TUFE_SDMX_TT10", "all")]


def test_attrs_and_cite(fake_sdmx: FakeSdmx) -> None:
    df = tuik.inflation()
    assert df.attrs["source"] == "TÜİK – Veri Portalı (SDMX)"
    assert "DF_TUFE_SDMX_TT10" in df.attrs["source_url"]
    assert df.attrs["dataflow"] == "DF_TUFE_SDMX_TT10"
    note = (
        "Index base 2025=100 from January 2026; earlier months are TÜİK's chained "
        "back-series. Rates of change are as published."
    )
    assert df.attrs["notes"] == [note]
    assert df.attrs["units"]["cpi"] == "index, 2025=100"
    assert df.attrs["units"]["annual_change"] == "percent"
    assert "DF_TUFE_SDMX_TT10" in tuik.cite(df)


def test_cached_second_call_no_request(fake_sdmx: FakeSdmx) -> None:
    tuik.inflation()
    tuik.inflation()
    assert len(fake_sdmx.calls) == 1


def test_refresh_redownloads(fake_sdmx: FakeSdmx) -> None:
    tuik.inflation()
    tuik.inflation(refresh=True)
    assert len(fake_sdmx.calls) == 2


def test_fresh_cache_needs_no_key(fake_sdmx: FakeSdmx, monkeypatch: pytest.MonkeyPatch) -> None:
    tuik.inflation()
    monkeypatch.delenv(KEY_ENV)
    fake_sdmx.auth_error = True
    assert len(tuik.inflation()) == len(CPI_MONTHS)
    assert len(fake_sdmx.calls) == 1


def _write_old_cache(key: str, payload: str) -> None:
    _cache.write(key, payload, datetime.now(timezone.utc) - timedelta(days=30))


def test_auth_error_with_stale_cache_warns_and_returns(fake_sdmx: FakeSdmx) -> None:
    _write_old_cache(CPI_KEY, make_cpi())
    fake_sdmx.auth_error = True
    with pytest.warns(UserWarning) as rec:
        df = tuik.inflation()
    assert len(df) == len(CPI_MONTHS)
    assert len(rec) == 1
    message = str(rec[0].message)
    assert "API key problem" in message and "TÜİK rejected the API key" in message
    assert "more text" not in message
    assert FAKE_KEY not in message


def test_auth_error_no_cache_raises(fake_sdmx: FakeSdmx) -> None:
    fake_sdmx.auth_error = True
    with pytest.raises(TuikAuthError):
        tuik.inflation()


def test_auth_error_refresh_raises(fake_sdmx: FakeSdmx) -> None:
    _write_old_cache(CPI_KEY, make_cpi())
    fake_sdmx.auth_error = True
    with pytest.raises(TuikAuthError):
        tuik.inflation(refresh=True)


def test_missing_degisim_series_not_cached(fake_sdmx: FakeSdmx) -> None:
    fake_sdmx.payloads["DF_TUFE_SDMX_TT10"] = make_cpi(drop_degisim="5")
    with pytest.raises(TuikResponseError, match="5"):
        tuik.inflation()
    assert _cache.read(CPI_KEY) is None


def test_gap_warns(fake_sdmx: FakeSdmx) -> None:
    fake_sdmx.payloads["DF_TUFE_SDMX_TT10"] = make_cpi(drop_month="2010-06")
    with pytest.warns(TuikDataWarning) as rec:
        tuik.inflation()
    # a gap must not make rate checks compare against the wrong month
    assert [str(w.message) for w in rec] == [
        "TÜİK source data inconsistency (months_contiguous): 2010 2010-06 missing"
    ]


def test_monthly_change_mismatch_warns(fake_sdmx: FakeSdmx) -> None:
    good = tuik.inflation().set_index("date")
    value = good.loc["2020-03-01", "monthly_change"] + 0.5
    fake_sdmx.payloads["DF_TUFE_SDMX_TT10"] = make_cpi(override={("2", "2020-03"): f"{value}"})
    with pytest.warns(TuikDataWarning, match="monthly_change_matches_index"):
        df = tuik.inflation(refresh=True)
    assert df.set_index("date").loc["2020-03-01", "monthly_change"] == round(value, 10)


def test_annual_change_mismatch_warns(fake_sdmx: FakeSdmx) -> None:
    fake_sdmx.payloads["DF_TUFE_SDMX_TT10"] = make_cpi(override={("4", "2015-07"): "99.0"})
    with pytest.warns(TuikDataWarning, match="annual_change_matches_index"):
        tuik.inflation()


def test_consistent_data_no_warning(fake_sdmx: FakeSdmx, recwarn: Any) -> None:
    tuik.inflation()
    assert not [w for w in recwarn if issubclass(w.category, UserWarning)]


def test_result_is_a_copy(fake_sdmx: FakeSdmx) -> None:
    first = tuik.inflation()
    first.loc[0, "cpi"] = -1.0
    first.attrs["notes"].append("x")
    second = tuik.inflation()
    assert second.loc[0, "cpi"] == 3.5
    assert len(second.attrs["notes"]) == 1


def test_stale_connection_fallback_single_warning(fake_sdmx: FakeSdmx) -> None:
    _write_old_cache(CPI_KEY, make_cpi())
    fake_sdmx.offline = True
    with pytest.warns(UserWarning) as rec:
        df = tuik.inflation()
    assert len(rec) == 1
    assert str(rec[0].message).startswith("Could not reach TÜİK")
    assert len(df) == len(CPI_MONTHS)
