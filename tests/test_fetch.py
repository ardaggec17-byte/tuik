import warnings
from datetime import datetime, timedelta, timezone
from typing import Any
from unittest.mock import Mock

import pandas as pd
import pytest
import responses

from tuik import _cache, _fetch, _http, _version
from tuik._fetch import attach_attrs, filter_years, get_raw
from tuik.errors import TuikConnectionError, TuikResponseError


def _boom() -> str:
    raise TuikConnectionError("x")


def test_fresh_cache_skips_download(tmp_cache: Any) -> None:
    stamp = datetime.now(timezone.utc) - timedelta(days=1)
    _cache.write("k", "cached", stamp)
    dl = Mock(return_value="new")
    payload, at = get_raw("k", dl)
    assert payload == "cached"
    assert at == stamp
    dl.assert_not_called()


def test_miss_downloads_and_writes(tmp_cache: Any) -> None:
    before = datetime.now(timezone.utc)
    payload, at = get_raw("k", lambda: "new")
    assert payload == "new"
    assert at.tzinfo is not None and at >= before
    entry = _cache.read("k")
    assert entry is not None and entry.payload == "new"


def test_refresh_forces_download(tmp_cache: Any) -> None:
    _cache.write("k", "cached", datetime.now(timezone.utc))
    dl = Mock(return_value="new")
    payload, _ = get_raw("k", dl, refresh=True)
    assert payload == "new"
    dl.assert_called_once()
    entry = _cache.read("k")
    assert entry is not None and entry.payload == "new"


def test_stale_cache_offline_warns(tmp_cache: Any) -> None:
    old = datetime.now(timezone.utc) - timedelta(days=30)
    _cache.write("k", "old", old)
    with pytest.warns(UserWarning, match="using cached data") as rec:
        payload, at = get_raw("k", _boom)
    assert payload == "old"
    assert at == old
    assert str(rec[0].message).startswith(
        f"Could not reach TÜİK; using cached data from {old.date().isoformat()}"
    )


def test_offline_no_cache_raises(tmp_cache: Any) -> None:
    with pytest.raises(TuikConnectionError):
        get_raw("k", _boom)


def test_response_error_not_masked_by_cache(tmp_cache: Any) -> None:
    _cache.write("k", "old", datetime.now(timezone.utc) - timedelta(days=30))

    def bad() -> str:
        raise TuikResponseError("changed")

    with pytest.raises(TuikResponseError):
        get_raw("k", bad)


def test_cache_write_failure_warns_and_returns(
    tmp_cache: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    def deny(*a: Any, **k: Any) -> None:
        raise PermissionError("nope")

    monkeypatch.setattr(_cache, "write", deny)
    with pytest.warns(UserWarning, match="could not write cache"):
        payload, _ = get_raw("k", lambda: "new")
    assert payload == "new"


def test_filter_years() -> None:
    df = pd.DataFrame({"year": [1990, 2000, 2007, 2008]})
    assert filter_years(df, None) is df
    assert filter_years(df, range(2000, 2008)).year.tolist() == [2000, 2007]
    out = filter_years(df, 2008)
    assert out.year.tolist() == [2008]
    assert out.index.tolist() == [0]
    assert filter_years(df, [1990, 2008, 1850]).year.tolist() == [1990, 2008]
    with pytest.raises(ValueError, match=r"Available years: \[1990, 2000, 2007, 2008\]"):
        filter_years(df, 1995)
    with pytest.raises(ValueError, match=r"No data for year\(s\) \[1995, 1996\]"):
        filter_years(df, [1996, 1995])


def test_filter_years_rejects_bad_types() -> None:
    df = pd.DataFrame({"year": [2000]})
    for bad in (True, "2000", [2000, "x"], [True], 2000.0):
        with pytest.raises(TypeError):
            filter_years(df, bad)  # type: ignore[arg-type]


def test_attach_attrs() -> None:
    df = pd.DataFrame({"a": [1]})
    at = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)
    out = attach_attrs(df, "https://example.org", at)
    assert out is df
    assert df.attrs["source"] == "TÜİK – Nüfus İstatistikleri Portalı"
    assert df.attrs["source_url"] == "https://example.org"
    assert df.attrs["retrieved_at"] == "2026-12-02T10:00:00+00:00"
    assert df.attrs["tuik_version"] == _version.__version__


def test_client_is_lazy_singleton(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_fetch, "_CLIENT", None)
    a = _fetch._client()
    assert _fetch._client() is a


def _reject(payload: str) -> None:
    raise TuikResponseError(f"bad payload {payload!r}")


def test_invalid_download_not_cached(tmp_cache: Any) -> None:
    with pytest.raises(TuikResponseError):
        get_raw("k", lambda: "bad", validate=_reject)
    assert _cache.read("k") is None


def test_invalid_download_keeps_existing_cache(tmp_cache: Any) -> None:
    old = datetime.now(timezone.utc) - timedelta(days=30)
    _cache.write("k", "good", old)
    with pytest.raises(TuikResponseError):
        get_raw("k", lambda: "bad", validate=_reject)
    entry = _cache.read("k")
    assert entry is not None and entry.payload == "good" and entry.retrieved_at == old
    _cache.write("k", "good", datetime.now(timezone.utc))
    with pytest.raises(TuikResponseError):
        get_raw("k", lambda: "bad", refresh=True, validate=_reject)
    entry = _cache.read("k")
    assert entry is not None and entry.payload == "good"


def test_validate_runs_on_download_only(tmp_cache: Any) -> None:
    seen: list[str] = []
    get_raw("k", lambda: "new", validate=seen.append)
    assert seen == ["new"]
    entry = _cache.read("k")
    assert entry is not None and entry.payload == "new"
    get_raw("k", lambda: "newer", validate=seen.append)
    assert seen == ["new"]


def test_get_parsed_parses_once(tmp_cache: Any) -> None:
    calls: list[str] = []

    def parse(p: str) -> int:
        calls.append(p)
        return len(p)

    value, _ = _fetch.get_parsed("k", lambda: "abc", parse)
    assert value == 3 and calls == ["abc"]
    value, _ = _fetch.get_parsed("k", lambda: "abcdef", parse)
    assert value == 3 and calls == ["abc", "abc"]


def test_filter_years_numpy() -> None:
    import numpy as np

    df = pd.DataFrame({"year": [2000, 2001]})
    assert filter_years(df, np.int64(2001)).year.tolist() == [2001]
    assert filter_years(df, np.array([2000, 2001])).year.tolist() == [2000, 2001]
    with pytest.raises(TypeError):
        filter_years(df, np.float64(2000.0))  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        filter_years(df, np.bool_(True))  # type: ignore[arg-type]


def test_403_falls_back_to_stale_cache(tmp_cache: Any) -> None:
    from tuik._http import NipClient

    old = datetime.now(timezone.utc) - timedelta(days=30)
    _cache.write("k", "old", old)

    def download() -> str:
        client = NipClient(page_delay=0, backoff=())
        with responses.RequestsMock() as r:
            r.get(_http.BASE + "/?value=P", body="")
            r.post(_http.INFO_URL, status=403)
            return client.fetch_table("P")

    with pytest.warns(UserWarning, match="using cached data"):
        payload, _ = get_raw("k", download)
    assert payload == "old"


def _two_stale_nested(stale_collector: Any) -> None:
    with stale_collector(), stale_collector():  # nested: joins the outer collector
        get_raw("ka", _boom)
        get_raw("kb", _boom)
        get_raw("ka", _boom)


def test_stale_collector_single_warning(tmp_cache: Any) -> None:
    from tuik._fetch import stale_collector

    old = datetime.now(timezone.utc) - timedelta(days=30)
    _cache.write("ka", "a", old)
    _cache.write("kb", "b", old - timedelta(days=1))
    with pytest.warns(UserWarning) as rec:
        _two_stale_nested(stale_collector)
    assert len(rec) == 1
    msg = str(rec[0].message)
    assert msg.startswith("Could not reach TÜİK; using cached data from ")
    assert "(ka)" in msg and "(kb)" in msg
    assert old.date().isoformat() in msg


def test_stale_collector_single_source_keeps_prefix(tmp_cache: Any) -> None:
    from tuik._fetch import stale_collector

    old = datetime.now(timezone.utc) - timedelta(days=30)
    _cache.write("ka", "a", old)
    with pytest.warns(UserWarning) as rec, stale_collector():
        get_raw("ka", _boom)
    assert len(rec) == 1
    assert str(rec[0].message).startswith(
        f"Could not reach TÜİK; using cached data from {old.date().isoformat()}"
    )


def test_stale_collector_quiet_when_fresh(tmp_cache: Any) -> None:
    from tuik._fetch import stale_collector

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with stale_collector():
            pass


def test_stale_collector_silent_when_exception_propagates(tmp_cache: Any) -> None:
    from tuik._fetch import stale_collector

    _cache.write("ka", "a", datetime.now(timezone.utc) - timedelta(days=30))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(RuntimeError, match="real"), stale_collector():
            get_raw("ka", _boom)
            raise RuntimeError("real")


def test_every_public_data_function_collects_stale() -> None:
    import tuik

    skip = {
        "provinces",
        "datasets",
        "cite",
        "clear_cache",
        "__version__",
        "search",
        "update_catalog",  # never uses an old copy
    }
    checked = []
    for name in tuik.__all__:
        obj = getattr(tuik, name)
        if name in skip or isinstance(obj, (str, type)):
            continue
        checked.append(name)
        assert getattr(obj, "__tuik_collects_stale__", False), f"{name} lacks @collects_stale"
    assert len(checked) >= 16
