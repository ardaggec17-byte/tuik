"""Tests for tuik.inflation() and tuik.unemployment() (synthetic SDMX responses)."""

from __future__ import annotations

import re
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


LFS_FLOW = "DF_ISGUCU_AYLIK_TEMEL_ISGUCU_C"
LFS_QUERY = "TR.M.ISGI_TIG.2+3+4+6+7+8.Y_GE15.N+S._T._Z."
LFS_MONTHS = months("2005-01", "2026-10")
LFS_VALUES = {"2": "30000", "3": "27000", "4": "3000", "6": "50.0", "7": "45.0", "8": "10.0"}


def lfs_key(g: str, sa: str, **kw: str) -> dict[str, str]:
    return {
        "REF_AREA": "TR",
        "FREQ": "M",
        "INDICATOR": "ISGI_TIG",
        "ISGUCU_GOSTERGE": g,
        "TEMEL_YAS": "Y_GE15",
        "SEASONAL_ADJUST": sa,
        "SEX": "_T",
        "FIIL_CALISMA_SURE": "_Z",
        "YAYIM_DONEMI": "2026_01",
        **kw,
    }


def make_lfs(
    *,
    drop: tuple[str, str] | None = None,
    start: dict[tuple[str, str], str] | None = None,
    override: dict[tuple[str, str, str], str] | None = None,
) -> str:
    """Constant labour force series; SA rates are N + 0.5. Includes distractor series."""
    series = []
    for g, base in LFS_VALUES.items():
        for sa in ("N", "S"):
            if (g, sa) == drop:
                continue
            value = base if sa == "N" or g in "234" else f"{float(base) + 0.5}"
            first = (start or {}).get((g, sa), LFS_MONTHS[0])
            obs: dict[str, str | None] = {m: value for m in LFS_MONTHS if m >= first}
            for (og, osa, m), v in (override or {}).items():
                if (og, osa) == (g, sa):
                    obs[m] = v
            series.append((lfs_key(g, sa), obs))
    series += [
        (lfs_key("8", "N", SEX="1"), {m: "77" for m in LFS_MONTHS}),
        (lfs_key("8", "N", TEMEL_YAS="Y15T24"), {m: "88" for m in LFS_MONTHS}),
        (lfs_key("1", "N"), {m: "60000" for m in LFS_MONTHS}),
        (lfs_key("5", "N"), {m: "30000" for m in LFS_MONTHS}),
    ]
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
    client = FakeSdmx({"DF_TUFE_SDMX_TT10": make_cpi(), LFS_FLOW: make_lfs()})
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
    assert "TUIK_API_KEY" in message and "github.com/ardaggec17-byte/tuik" in message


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


# --- unemployment --------------------------------------------------------------

LFS_COLUMNS = [
    "date",
    "unemployment_rate",
    "unemployment_rate_sa",
    "employment_rate",
    "employment_rate_sa",
    "participation_rate",
    "participation_rate_sa",
    "labour_force",
    "employed",
    "unemployed",
]
LFS_NOTE = (
    "TÜİK changed the Labour Force Survey methodology in 2021; "
    "see TÜİK metadata before comparing across 2021"
)


def test_unemployment_columns_dtypes(fake_sdmx: FakeSdmx) -> None:
    df = tuik.unemployment()
    assert list(df.columns) == LFS_COLUMNS
    assert df["date"].dtype == "datetime64[ns]"
    for c in ("labour_force", "employed", "unemployed"):
        assert df[c].dtype == "Int64"
    for c in LFS_COLUMNS[1:7]:
        assert df[c].dtype == "float64"
    assert df["date"].iloc[0] == pd.Timestamp("2005-01-01")
    assert df["date"].iloc[-1] == pd.Timestamp("2026-10-01")
    assert fake_sdmx.calls == [(LFS_FLOW, LFS_QUERY)]


def test_distractors_ignored(fake_sdmx: FakeSdmx) -> None:
    row = tuik.unemployment().iloc[0]
    assert row["unemployment_rate"] == 10.0
    assert row["unemployment_rate_sa"] == 10.5
    assert row["labour_force"] == 30000


@pytest.mark.parametrize("drop", [("8", "S"), ("4", "N")])
def test_missing_required_series_not_cached(fake_sdmx: FakeSdmx, drop: tuple[str, str]) -> None:
    fake_sdmx.payloads[LFS_FLOW] = make_lfs(drop=drop)
    with pytest.raises(TuikResponseError):
        tuik.unemployment()
    assert _cache.read("sdmx-isgucu-aylik-temel") is None


def test_sa_count_series_not_required(fake_sdmx: FakeSdmx) -> None:
    fake_sdmx.payloads[LFS_FLOW] = make_lfs(drop=("2", "S"))
    assert len(tuik.unemployment()) == len(LFS_MONTHS)


def test_sa_series_starting_later_is_nan(fake_sdmx: FakeSdmx, recwarn: Any) -> None:
    fake_sdmx.payloads[LFS_FLOW] = make_lfs(start={("6", "S"): "2006-01"})
    df = tuik.unemployment().set_index("date")
    assert df.loc["2005-01-01":"2005-12-01", "participation_rate_sa"].isna().all()
    assert df.loc["2006-01-01", "participation_rate_sa"] == 50.5
    assert not [w for w in recwarn if issubclass(w.category, UserWarning)]


def test_float_artifact_rate(fake_sdmx: FakeSdmx) -> None:
    fake_sdmx.payloads[LFS_FLOW] = make_lfs(override={("8", "S", "2026-10"): "8.299999999999999"})
    df = tuik.unemployment()
    assert df["unemployment_rate_sa"].iloc[-1] == 8.3


def test_non_integer_count_warns(fake_sdmx: FakeSdmx) -> None:
    fake_sdmx.payloads[LFS_FLOW] = make_lfs(override={("4", "N", "2010-03"): "3000.5"})
    with pytest.warns(TuikDataWarning, match="counts_are_integers"):
        df = tuik.unemployment()
    assert df.set_index("date").loc["2010-03-01", "unemployed"] is pd.NA


def test_rate_out_of_range_warns(fake_sdmx: FakeSdmx) -> None:
    fake_sdmx.payloads[LFS_FLOW] = make_lfs(override={("7", "S", "2012-01"): "145.0"})
    with pytest.warns(TuikDataWarning, match="rates_in_range"):
        tuik.unemployment()


def test_labour_force_sum_warns(fake_sdmx: FakeSdmx) -> None:
    fake_sdmx.payloads[LFS_FLOW] = make_lfs(override={("3", "N", "2015-05"): "26990"})
    with pytest.warns(TuikDataWarning, match="labour_force_sum"):
        tuik.unemployment()


def test_rate_counts_mismatch_warns(fake_sdmx: FakeSdmx) -> None:
    fake_sdmx.payloads[LFS_FLOW] = make_lfs(override={("8", "N", "2018-08"): "10.5"})
    with pytest.warns(TuikDataWarning, match="unemployment_rate_matches_counts"):
        tuik.unemployment()


def test_unemployment_gap_warns(fake_sdmx: FakeSdmx) -> None:
    obs_2010_06 = (
        r'<generic:Obs><generic:ObsDimension id="TIME_PERIOD" value="2010-06" />'
        r'<generic:ObsValue value="[^"]*" /></generic:Obs>'
    )
    fake_sdmx.payloads[LFS_FLOW] = re.sub(obs_2010_06, "", make_lfs())
    with pytest.warns(TuikDataWarning) as rec:
        tuik.unemployment()
    assert [str(w.message) for w in rec] == [
        "TÜİK source data inconsistency (months_contiguous): 2010 2010-06 missing"
    ]


def test_consistent_lfs_no_warning(fake_sdmx: FakeSdmx, recwarn: Any) -> None:
    tuik.unemployment()
    assert not [w for w in recwarn if issubclass(w.category, UserWarning)]


def test_unemployment_attrs(fake_sdmx: FakeSdmx) -> None:
    df = tuik.unemployment()
    assert df.attrs["notes"] == [LFS_NOTE]
    assert df.attrs["dataflow"] == LFS_FLOW
    assert df.attrs["units"]["labour_force"] == "thousand persons"
    assert df.attrs["units"]["unemployment_rate_sa"] == "percent"
    assert LFS_FLOW in tuik.cite(df)


def test_unemployment_auth_fallback(fake_sdmx: FakeSdmx) -> None:
    _write_old_cache("sdmx-isgucu-aylik-temel", make_lfs())
    fake_sdmx.auth_error = True
    with pytest.warns(UserWarning, match="API key problem"):
        assert len(tuik.unemployment()) == len(LFS_MONTHS)


def test_merge_on_date(fake_sdmx: FakeSdmx) -> None:
    infl, lfs = tuik.inflation(), tuik.unemployment()
    assert infl["date"].dtype == lfs["date"].dtype == "datetime64[ns]"
    merged = infl.merge(lfs, on="date")
    assert len(merged) == 262
    assert merged["date"].is_unique


@pytest.mark.parametrize("flow", ["DF_TUFE_SDMX_TT10", LFS_FLOW])
def test_series_without_observations_not_cached(fake_sdmx: FakeSdmx, flow: str) -> None:
    keys = (
        [cpi_key(d) for d in "12345"]
        if flow != LFS_FLOW
        else [lfs_key(g, sa) for g in LFS_VALUES for sa in ("N", "S")]
    )
    fake_sdmx.payloads[flow] = make_generic([(k, {}) for k in keys])
    call = tuik.inflation if flow != LFS_FLOW else tuik.unemployment
    with pytest.raises(TuikResponseError, match="no observations"):
        call()
    assert _cache.read("sdmx-tufe-tt10") is None
    assert _cache.read("sdmx-isgucu-aylik-temel") is None
