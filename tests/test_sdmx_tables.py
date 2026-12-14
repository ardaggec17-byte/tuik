"""Tests for ``tuik.sdmx_table()`` and the frame cache."""

from __future__ import annotations

import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest
import responses

import tuik
from tuik import _cache, _sdmx, sdmx_tables
from tuik._sdmx import DATA_BASE, KEY_ENV, MISSING_KEY_MESSAGE, TOKEN_URL, SdmxClient
from tuik._sdmx_struct import STRUCT_BASE
from tuik.errors import TuikAuthError, TuikConnectionError

FIX = Path(__file__).parent / "fixtures"
FLOW = "DF_KUMES_HAYVANCILIK_KULUCKAHANE"
DATA = (FIX / "sdmx_data" / "annual.xml").read_text(encoding="utf-8")
STRUCT = (FIX / "sdmx_struct" / "DSD_TARIM_KUMES_HAY.xml").read_text(encoding="utf-8")
DATA_URL = f"{DATA_BASE}/TR,{FLOW},1.0/all"
STRUCT_URL = f"{STRUCT_BASE}/TR/DSD_TARIM_KUMES_HAY/1.1?references=children"


class FakeSdmx:
    def __init__(self) -> None:
        self.data_calls: list[tuple[str, str, str]] = []
        self.struct_calls: list[tuple[str, str]] = []
        self.fail: Exception | None = None

    def fetch_data(self, dataflow: str, key: str = "all", version: str = "1.0") -> str:
        self.data_calls.append((dataflow, key, version))
        if self.fail is not None:
            raise self.fail
        return DATA

    def fetch_structure(self, dsd: str, version: str) -> str:
        self.struct_calls.append((dsd, version))
        return STRUCT


@pytest.fixture
def fake(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> FakeSdmx:
    f = FakeSdmx()
    monkeypatch.setattr(_sdmx, "_CLIENT", f)
    return f


def test_end_to_end_from_fixtures(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(KEY_ENV, "sk-test-NOT-REAL")
    monkeypatch.setattr(_sdmx, "_CLIENT", SdmxClient(min_interval=0, backoff=(0, 0, 0, 0)))
    with responses.RequestsMock() as rsps:
        rsps.post(TOKEN_URL, json={"access_token": "t", "expires_in": 300})
        rsps.get(DATA_URL, body=DATA)
        rsps.get(STRUCT_URL, body=STRUCT)
        df = tuik.sdmx_table(FLOW)
    assert list(df.columns) == [
        "period",
        "date",
        "kumes_hayvan_turu",
        "kumes_hayvan_turu_code",
        "is_total",
        "value",
        "status",
    ]
    assert len(df) == 45
    assert df.attrs["source"] == f"TÜİK – Veri Portalı (SDMX), {FLOW}"
    assert df.attrs["source_url"] == DATA_URL
    assert df.attrs["title_en"] == "Total Installed Capacity of Incubators"
    assert df.attrs["title_tr"].startswith("Kuluçkahane")
    assert df.attrs["constant"]["cografi_kapsam"] == "Türkiye"
    assert df.attrs["tuik_version"] == tuik.__version__
    assert "retrieved_at" in df.attrs


def test_second_call_uses_cache(fake: FakeSdmx) -> None:
    first = tuik.sdmx_table(FLOW)
    second = tuik.sdmx_table(FLOW)
    assert len(fake.data_calls) == 1 and len(fake.struct_calls) == 1
    pd.testing.assert_frame_equal(first, second)
    assert second.attrs == first.attrs


def test_version_is_passed(fake: FakeSdmx, monkeypatch: pytest.MonkeyPatch) -> None:
    tuik.sdmx_table(FLOW.lower())
    assert fake.data_calls == [(FLOW, "all", "1.0")]
    assert fake.struct_calls == [("DSD_TARIM_KUMES_HAY", "1.1")]


def test_refresh_downloads_again(fake: FakeSdmx) -> None:
    tuik.sdmx_table(FLOW)
    tuik.sdmx_table(FLOW, refresh=True)
    assert len(fake.data_calls) == 2


def test_old_cache_downloads_again(fake: FakeSdmx) -> None:
    df = tuik.sdmx_table(FLOW)
    _cache.write_frame("sdmx-df-kumes-hayvancilik-kuluckahane", df, _days_ago(8))
    tuik.sdmx_table(FLOW)
    assert len(fake.data_calls) == 2


def _days_ago(n: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=n)


def test_stale_cache_used_when_offline(fake: FakeSdmx) -> None:
    df = tuik.sdmx_table(FLOW)
    _cache.write_frame("sdmx-df-kumes-hayvancilik-kuluckahane", df, _days_ago(30))
    fake.fail = TuikConnectionError("down")
    with pytest.warns(UserWarning, match="using cached data from"):
        again = tuik.sdmx_table(FLOW)
    pd.testing.assert_frame_equal(df, again)


def test_offline_without_cache_raises(fake: FakeSdmx) -> None:
    fake.fail = TuikConnectionError("down")
    with pytest.raises(TuikConnectionError):
        tuik.sdmx_table(FLOW)


def test_start_end_filter(fake: FakeSdmx) -> None:
    df = tuik.sdmx_table(FLOW, start=2015, end="2017")
    assert set(df["period"]) <= {"2015", "2016", "2017"} and len(df) > 0
    monthly = tuik.sdmx_table(FLOW, start="2016-01", end=pd.Timestamp("2016-12-31"))
    assert set(monthly["period"]) == {"2016"}


def test_quarter_string_rejected_before_download(fake: FakeSdmx) -> None:
    with pytest.raises(ValueError, match="2024-Q2"):
        tuik.sdmx_table(FLOW, start="2024-Q2")
    assert fake.data_calls == []


def test_no_data_flow_raises_without_request(fake: FakeSdmx) -> None:
    with pytest.raises(ValueError, match="TÜİK has published no data for DF_KBS yet"):
        tuik.sdmx_table("DF_KBS")
    assert fake.data_calls == [] and fake.struct_calls == []


def test_unknown_flow_raises_without_request(fake: FakeSdmx) -> None:
    with pytest.raises(ValueError, match="Unknown SDMX table"):
        tuik.sdmx_table("DF_NOPE_NOPE")
    assert fake.data_calls == []


def test_large_flow_warns(fake: FakeSdmx, monkeypatch: pytest.MonkeyPatch) -> None:
    row = sdmx_tables.flow(FLOW).copy()
    row["large"] = True
    monkeypatch.setattr(sdmx_tables, "flow", lambda _id: row)
    with pytest.warns(UserWarning, match=f"{FLOW}.*over 100 MB"):
        tuik.sdmx_table(FLOW)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        tuik.sdmx_table(FLOW)  # cached: no download, no warning


def test_missing_key_message_mentions_get(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(KEY_ENV, raising=False)
    monkeypatch.setattr(_sdmx, "_CLIENT", SdmxClient(min_interval=0, backoff=(0, 0, 0, 0)))
    assert 'tuik.get("DF_' in MISSING_KEY_MESSAGE.splitlines()[0]
    with pytest.raises(TuikAuthError, match="DF_"):
        tuik.sdmx_table(FLOW)


def test_save_xlsx(fake: FakeSdmx, tmp_path: Path) -> None:
    pytest.importorskip("openpyxl")
    out = tmp_path / "t.xlsx"
    tuik.sdmx_table(FLOW, save=str(out))
    sheets = pd.read_excel(out, sheet_name=None, header=None)
    source = sheets["Kaynak"]
    assert f"TÜİK – Veri Portalı (SDMX), {FLOW}" in source[1].tolist()


def test_frame_cache_round_trip(tmp_cache: Path) -> None:
    df = pd.DataFrame(
        {
            "period": ["2020", "2020-Q2", "NA"],
            "date": pd.to_datetime(["2020-01-01", "2020-04-01", None]).astype("datetime64[ns]"),
            "label": ["Türkiye", "", "NA"],
            "is_total": [True, False, False],
            "value": [0.1 + 0.2, float("nan"), 1e-12],
            "status": ["", "Geçici", ""],
        }
    )
    df.attrs = {"source": "x", "constant": {"a": "b"}}
    when = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    _cache.write_frame("sdmx-test", df, when)
    got = _cache.read_frame("sdmx-test")
    assert got is not None
    back, at = got
    assert at == when
    pd.testing.assert_frame_equal(back, df)
    assert back.attrs == df.attrs
    assert list(back.dtypes.astype(str)) == list(df.dtypes.astype(str))


def test_frame_cache_missing_or_broken(tmp_cache: Path) -> None:
    assert _cache.read_frame("sdmx-none") is None
    (tmp_cache / "sdmx-bad.meta.json").write_text("{", encoding="utf-8")
    assert _cache.read_frame("sdmx-bad") is None


def test_clear_removes_frames(tmp_cache: Path) -> None:
    _cache.write_frame("sdmx-x", pd.DataFrame({"a": [1.0]}), datetime.now(timezone.utc))
    assert any(tmp_cache.iterdir())
    tuik.clear_cache()
    assert not [p for p in tmp_cache.iterdir() if p.name.startswith("sdmx-x")]


def test_stale_cache_used_when_structure_unreachable(
    fake: FakeSdmx, monkeypatch: pytest.MonkeyPatch
) -> None:
    df = tuik.sdmx_table(FLOW)
    _cache.write_frame("sdmx-df-kumes-hayvancilik-kuluckahane", df, _days_ago(30))
    struct_key = "sdmx-struct2-dsd-tarim-kumes-hay-v1-1"
    entry = _cache.read(struct_key)
    assert entry is not None
    _cache.write(struct_key, entry.payload, _days_ago(31))  # structure must be downloaded

    def down(dsd: str, version: str) -> str:
        raise TuikConnectionError("down")

    monkeypatch.setattr(fake, "fetch_structure", down)
    with pytest.warns(UserWarning, match="using cached data from"):
        again = tuik.sdmx_table(FLOW, refresh=False)
    pd.testing.assert_frame_equal(df, again)


def test_totals_checked_on_download_only(fake: FakeSdmx, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []
    monkeypatch.setattr(sdmx_tables, "check_totals", lambda df, struct: calls.append(len(df)) or [])
    tuik.sdmx_table(FLOW)
    tuik.sdmx_table(FLOW)  # from the cache: not checked again
    assert calls == [45]


def test_fixture_table_has_consistent_totals(fake: FakeSdmx) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error", tuik.TuikDataWarning)
        tuik.sdmx_table(FLOW)
