"""Tests for ``tuik.sdmx_table()`` and the frame cache."""

from __future__ import annotations

import json
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest
import responses

import tuik
from sdmx_fixtures import ATIKSU, REG, AtiksuFake
from tuik import _cache, _sdmx, sdmx_tables
from tuik._sdmx import DATA_BASE, KEY_ENV, MISSING_KEY_MESSAGE, TOKEN_URL, SdmxClient
from tuik._sdmx_filter import series_key
from tuik._sdmx_struct import STRUCT_BASE, parse_structure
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
        self.years: list[tuple[int | None, int | None] | None] = []

    def fetch_data(
        self,
        dataflow: str,
        key: str = "all",
        version: str = "1.0",
        *,
        progress: bool = False,
        years: tuple[int | None, int | None] | None = None,
        compact: bool = False,
    ) -> str:
        self.compact = compact
        self.data_calls.append((dataflow, key, version))
        self.years.append(years)
        if years and years[0] is not None and years[0] > 2030:
            raise _sdmx.NotFound("HTTP 404 from u")  # TÜİK: no data in those years
        if self.fail is not None:
            raise self.fail
        return DATA

    def fetch_structure(self, dsd: str, version: str) -> str:
        self.struct_calls.append((dsd, version))
        return STRUCT

    def fetch_constraint(self, dataflow: str, version: str) -> str:
        raise _sdmx.NotFound("HTTP 404 from u")  # no recorded answer for this table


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
    with pytest.raises(ValueError, match="TÜİK has published no data for DF_UGOC_T8 yet"):
        tuik.sdmx_table("DF_UGOC_T8")
    assert fake.data_calls == [] and fake.struct_calls == []


def test_unknown_flow_raises_without_request(fake: FakeSdmx) -> None:
    with pytest.raises(ValueError, match="Unknown SDMX table"):
        tuik.sdmx_table("DF_NOPE_NOPE")
    assert fake.data_calls == []


def test_large_flow_warns(fake: FakeSdmx, monkeypatch: pytest.MonkeyPatch) -> None:
    row = sdmx_tables.flow(FLOW).copy()
    row["large"] = True
    monkeypatch.setattr(sdmx_tables, "flow", lambda _id: row)
    with pytest.warns(UserWarning, match=f"{FLOW}.*very large table"):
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
    monkeypatch.setattr(
        sdmx_tables, "check_totals", lambda df, struct, **kw: calls.append(len(df)) or []
    )
    tuik.sdmx_table(FLOW)
    tuik.sdmx_table(FLOW)  # from the cache: not checked again
    assert calls == [45]


def test_fixture_table_has_consistent_totals(fake: FakeSdmx) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error", tuik.TuikDataWarning)
        tuik.sdmx_table(FLOW)


# --- filters= and lang= on the wastewater table ----------------------------------


@pytest.fixture
def atiksu(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> AtiksuFake:
    f = AtiksuFake()
    monkeypatch.setattr(_sdmx, "_CLIENT", f)
    return f


SEA_PERCENT = {"alici_ortam": "Deniz", "olcu_birimi": "Yüzde"}


def test_filtered_download_sends_key(atiksu: AtiksuFake) -> None:
    df = tuik.sdmx_table(ATIKSU, filters=SEA_PERCENT)
    struct = parse_structure((REG / "atiksu.dsd.xml").read_text(encoding="utf-8"), "u")
    used = sdmx_tables.available(ATIKSU, "1.0")[0]
    chosen = {"ALICI_ORTAM": ["1"], "UNIT_MEASURE": ["PT"]}
    assert atiksu.data_calls == [(ATIKSU, series_key(struct, used, chosen), "1.0")]
    assert "alici_ortam" not in df.columns and "olcu_birimi" not in df.columns
    assert df.attrs["constant"]["alici_ortam"] == "Deniz"
    assert df.attrs["filters"] == chosen
    row = df[(df["period"] == "2002") & (df["aritma_durumu_code"] == "_T")]
    assert list(row["value"]) == [74.8]


def test_filter_server_and_local_paths_agree(
    atiksu: AtiksuFake, monkeypatch: pytest.MonkeyPatch
) -> None:
    filters = {"alici_ortam": ["Deniz", "Akarsu"], "aritma_durumu": "Arıtılan"}
    server = tuik.sdmx_table(ATIKSU, filters=filters)
    _cache.clear()
    monkeypatch.setattr(sdmx_tables, "MAX_URL", 0)
    with pytest.warns(UserWarning, match="whole table"):
        local = tuik.sdmx_table(ATIKSU, filters=filters)
    assert atiksu.data_calls[-1][1] == "all"
    pd.testing.assert_frame_equal(server, local)
    skip = {"source_url", "retrieved_at"}  # what was asked of TÜİK, and when
    assert {k: v for k, v in server.attrs.items() if k not in skip} == {
        k: v for k, v in local.attrs.items() if k not in skip
    }
    assert local.attrs["source_url"].endswith("/all")


@pytest.mark.filterwarnings("ignore::tuik.TuikDataWarning")  # 2002 is wrong at TÜİK
def test_filtered_uses_fresh_full_cache_without_request(atiksu: AtiksuFake) -> None:
    full = tuik.sdmx_table(ATIKSU)
    sea = tuik.sdmx_table(ATIKSU, filters={"alici_ortam": "Deniz"})
    assert len(atiksu.data_calls) == 1
    assert set(sea["aritma_durumu_code"]) == {"_T", "1", "2"}
    assert len(sea) == (full["alici_ortam_code"] == "1").sum()


@pytest.mark.filterwarnings("ignore::tuik.TuikDataWarning")  # 2002 is wrong at TÜİK
def test_empty_filter_is_unfiltered(atiksu: AtiksuFake) -> None:
    a = tuik.sdmx_table(ATIKSU, filters={})
    b = tuik.sdmx_table(ATIKSU, filters=None)
    c = tuik.sdmx_table(ATIKSU)
    assert atiksu.constraint_calls == 0
    assert atiksu.data_calls == [(ATIKSU, "all", "1.0")]
    assert "filters" not in a.attrs
    pd.testing.assert_frame_equal(a, b)
    pd.testing.assert_frame_equal(a, c)


def test_unknown_filter_makes_no_data_request(atiksu: AtiksuFake) -> None:
    with pytest.raises(ValueError, match="Deniz"):
        tuik.sdmx_table(ATIKSU, filters={"alici_ortam": "Denizz"})
    with pytest.raises(ValueError, match="no column"):
        tuik.sdmx_table(ATIKSU, filters={"renk": "mavi"})
    assert atiksu.data_calls == []


def test_no_observation_for_combination_warns_and_returns_empty(atiksu: AtiksuFake) -> None:
    atiksu.missing = True
    with pytest.warns(UserWarning, match="no data for these filters"):
        df = tuik.sdmx_table(ATIKSU, filters={"alici_ortam": "Deniz"})
    assert df.empty
    assert list(df.columns[-3:]) == ["is_total", "value", "status"]


@pytest.mark.filterwarnings("ignore::tuik.TuikDataWarning")  # 2002 is wrong at TÜİK
def test_lang_en_cached_separately(atiksu: AtiksuFake) -> None:
    tr = tuik.sdmx_table(ATIKSU)
    en = tuik.sdmx_table(ATIKSU, lang="en")
    assert "receiving_bodies" in en.columns and "alici_ortam" in tr.columns
    assert "Sea" in set(en["receiving_bodies"])
    assert len(atiksu.data_calls) == 2
    again = tuik.sdmx_table(ATIKSU, lang="en")
    assert len(atiksu.data_calls) == 2
    pd.testing.assert_frame_equal(en, again)


def test_invalid_lang_raises(atiksu: AtiksuFake) -> None:
    with pytest.raises(ValueError, match="lang"):
        tuik.sdmx_table(ATIKSU, lang="de")
    assert atiksu.data_calls == []


def test_filter_cutting_parts_raises_no_warning(atiksu: AtiksuFake) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error", tuik.TuikDataWarning)
        tuik.sdmx_table(ATIKSU, filters={"alici_ortam": ["Toplam", "Deniz"]})


def test_get_passes_filters_lang_progress(atiksu: AtiksuFake) -> None:
    df = tuik.get(ATIKSU, filters={"receiving_bodies": "Sea"}, lang="en", progress=False)
    assert df.attrs["constant"]["receiving_bodies"] == "Sea"


def test_catalog_dataset_rejects_filters() -> None:
    with pytest.raises(TypeError):
        tuik.get("population", filters={})
    with pytest.raises(TypeError):
        tuik.get("population", lang="en")


# --- asking TÜİK only for the years wanted ----------------------------------------


def test_years_sent_to_tuik(fake: FakeSdmx) -> None:
    df = tuik.sdmx_table(FLOW, start=2015, end="2017")
    assert fake.years == [(2015, 2017)]
    assert set(df["period"]) <= {"2015", "2016", "2017"}  # still trimmed here
    tuik.sdmx_table(FLOW, start="2016-03", refresh=True)
    assert fake.years[-1] == (2016, None)
    tuik.sdmx_table(FLOW, refresh=True)
    assert fake.years[-1] is None


def test_full_cache_serves_year_request(fake: FakeSdmx) -> None:
    tuik.sdmx_table(FLOW)
    df = tuik.sdmx_table(FLOW, start=2015, end=2016)
    assert len(fake.data_calls) == 1
    assert set(df["period"]) <= {"2015", "2016"} and len(df) > 0


def test_year_download_cached_apart_from_full_table(fake: FakeSdmx) -> None:
    tuik.sdmx_table(FLOW, start=2015, end=2016)
    tuik.sdmx_table(FLOW, start=2015, end=2016)
    assert len(fake.data_calls) == 1
    full = tuik.sdmx_table(FLOW)
    assert len(fake.data_calls) == 2 and fake.years[-1] is None
    assert len(full) == 45


def test_fetch_data_years_in_url(monkeypatch: pytest.MonkeyPatch) -> None:
    client = SdmxClient(min_interval=0, backoff=(0, 0, 0, 0))
    seen: list[str] = []
    monkeypatch.setattr(client, "_get", lambda url, accept, progress=None: seen.append(url) or "")
    client.fetch_data(FLOW, "all", "1.0", years=(2015, 2017))
    client.fetch_data(FLOW, "all", "1.0", years=(2015, None))
    client.fetch_data(FLOW, "all", "1.0", years=(None, 2017))
    client.fetch_data(FLOW, "all", "1.0")
    assert seen == [
        f"{DATA_URL}?startPeriod=2015&endPeriod=2017",
        f"{DATA_URL}?startPeriod=2015",
        f"{DATA_URL}?endPeriod=2017",
        DATA_URL,
    ]


def test_tables_are_asked_for_in_the_compact_format(
    fake: FakeSdmx, monkeypatch: pytest.MonkeyPatch
) -> None:
    tuik.sdmx_table(FLOW)
    assert fake.compact
    client = SdmxClient(min_interval=0)
    seen: list[str] = []
    monkeypatch.setattr(
        client, "_get", lambda url, accept, progress=None: seen.append(accept) or ""
    )
    client.fetch_data(FLOW)
    client.fetch_data(FLOW, compact=True)
    assert "genericdata" in seen[0] and "structurespecificdata" in seen[1]


def test_years_without_data_give_empty_table(fake: FakeSdmx) -> None:
    with pytest.warns(UserWarning):
        df = tuik.sdmx_table(FLOW, start=2031)
    assert df.empty
    assert fake.years == [(2031, None)]


def test_empty_filtered_table_keeps_breakdown_columns(atiksu: AtiksuFake) -> None:
    full = tuik.sdmx_table(ATIKSU, filters={"alici_ortam": "Deniz"})
    _cache.clear()
    atiksu.missing = True
    with pytest.warns(UserWarning, match="no data for these filters"):
        empty = tuik.sdmx_table(ATIKSU, filters={"alici_ortam": "Deniz"})
    assert empty.empty
    assert list(empty.columns) == list(full.columns)
    assert dict(empty.dtypes) == dict(full.dtypes)
    assert empty.attrs["constant"] == full.attrs["constant"]


# --- 0.8.1: source_url of cached tables, and filters without a connection ---------


def test_cached_year_request_keeps_source_url(fake: FakeSdmx) -> None:
    first = tuik.sdmx_table(FLOW, start=2020)
    again = tuik.sdmx_table(FLOW, start=2020)
    assert len(fake.data_calls) == 1
    assert first.attrs["source_url"] == f"{DATA_URL}?startPeriod=2020"
    assert again.attrs["source_url"] == first.attrs["source_url"]


def test_cached_filter_keeps_source_url(atiksu: AtiksuFake) -> None:
    first = tuik.sdmx_table(ATIKSU, filters=SEA_PERCENT)
    again = tuik.sdmx_table(ATIKSU, filters=SEA_PERCENT)
    assert len(atiksu.data_calls) == 1
    assert not first.attrs["source_url"].endswith("/all")
    assert again.attrs["source_url"] == first.attrs["source_url"]


def test_wider_cache_reports_its_own_source_url(fake: FakeSdmx) -> None:
    tuik.sdmx_table(FLOW)
    assert tuik.sdmx_table(FLOW, start=2020).attrs["source_url"] == DATA_URL


def test_cache_written_by_0_8_0_has_source_url(fake: FakeSdmx) -> None:
    df = tuik.sdmx_table(FLOW)
    df.attrs = {"constant": df.attrs["constant"]}  # what 0.8.0 stored
    _cache.write_frame("sdmx-df-kumes-hayvancilik-kuluckahane", df, _days_ago(1))
    assert tuik.sdmx_table(FLOW).attrs["source_url"] == DATA_URL


def _age_cache(days: int) -> None:
    """Make every cached file ``days`` old."""
    for path in _cache.cache_dir().glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        data["retrieved_at"] = _days_ago(days).isoformat()
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def test_stale_filtered_table_used_when_offline(atiksu: AtiksuFake) -> None:
    df = tuik.sdmx_table(ATIKSU, filters=SEA_PERCENT)
    _age_cache(40)  # older than the structure (30 days) and the codes (7 days)
    atiksu.offline = True
    with pytest.warns(UserWarning, match="using cached data from") as caught:
        again = tuik.sdmx_table(ATIKSU, filters=SEA_PERCENT)
    assert len(caught) == 1
    pd.testing.assert_frame_equal(df, again)


@pytest.mark.filterwarnings("ignore::tuik.TuikDataWarning")
def test_stale_full_table_serves_filter_when_offline(atiksu: AtiksuFake) -> None:
    tuik.sdmx_table(ATIKSU)
    sea = tuik.sdmx_table(ATIKSU, filters={"alici_ortam": "Deniz"})
    for path in _cache.cache_dir().glob("*-f-*"):
        path.unlink()  # only the whole table is left
    _age_cache(40)
    atiksu.offline = True
    with pytest.warns(UserWarning, match="using cached data from"):
        again = tuik.sdmx_table(ATIKSU, filters={"alici_ortam": "Deniz"})
    pd.testing.assert_frame_equal(sea, again)
    assert again.attrs["filters"] == {"ALICI_ORTAM": ["1"]}


def test_stale_full_table_serves_years_when_offline(fake: FakeSdmx) -> None:
    full = tuik.sdmx_table(FLOW)
    _age_cache(40)
    fake.fail = TuikConnectionError("down")
    with pytest.warns(UserWarning, match="using cached data from"):
        recent = tuik.sdmx_table(FLOW, start=2020)
    assert len(recent) == (full["date"] >= "2020-01-01").sum() > 0


def test_filter_offline_without_any_cache_raises(atiksu: AtiksuFake) -> None:
    atiksu.offline = True
    with pytest.raises(TuikConnectionError):
        tuik.sdmx_table(ATIKSU, filters=SEA_PERCENT)


def test_info_uses_stale_codes_when_offline(atiksu: AtiksuFake) -> None:
    info = tuik.sdmx_info(ATIKSU)
    _age_cache(40)
    atiksu.offline = True
    with pytest.warns(UserWarning, match="using cached data from") as caught:
        again = tuik.sdmx_info(ATIKSU)
    assert len(caught) == 1
    pd.testing.assert_frame_equal(info, again)
    assert again.attrs == info.attrs
