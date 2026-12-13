"""Tests for the key-based TÜİK SDMX client (``tuik._sdmx.SdmxClient``)."""

from __future__ import annotations

import itertools
from pathlib import Path
from urllib.parse import parse_qs

import pytest
import requests
import responses

from tuik import _sdmx, _version
from tuik._sdmx import ACCEPT, DATA_BASE, KEY_ENV, TOKEN_URL, SdmxClient
from tuik.errors import TuikAuthError, TuikConnectionError, TuikResponseError

FAKE_KEY = "sk-test-NOT-REAL-7f3a"
DATA_URL = f"{DATA_BASE}/TR,DF_X,1.0/all"


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> FakeClock:
    c = FakeClock()
    monkeypatch.setattr(_sdmx.time, "monotonic", c.monotonic)
    monkeypatch.setattr(_sdmx.time, "sleep", c.sleep)
    return c


@pytest.fixture
def rsps():
    with responses.RequestsMock() as r:
        yield r


@pytest.fixture(autouse=True)
def key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(KEY_ENV, FAKE_KEY)


def _client() -> SdmxClient:
    return SdmxClient(backoff=(0, 0, 0, 0))


def _token(rsps: responses.RequestsMock, tok: str = "tok1", expires: int = 300) -> None:
    rsps.post(TOKEN_URL, json={"access_token": tok, "expires_in": expires, "token_type": "Bearer"})


def _token_posts(rsps: responses.RequestsMock) -> list[responses.Call]:
    return [c for c in rsps.calls if c.request.method == "POST"]


def _data_gets(rsps: responses.RequestsMock) -> list[responses.Call]:
    return [c for c in rsps.calls if c.request.method == "GET"]


def test_missing_key_raises_auth_error(rsps, clock, monkeypatch) -> None:
    monkeypatch.delenv(KEY_ENV)
    with pytest.raises(TuikAuthError) as info:
        _client().fetch_data("DF_X")
    assert "TUIK_API_KEY" in str(info.value)
    assert "info@tuik.gov.tr" in str(info.value)
    assert len(rsps.calls) == 0


def test_blank_key_raises_auth_error(rsps, clock, monkeypatch) -> None:
    monkeypatch.setenv(KEY_ENV, "  ")
    with pytest.raises(TuikAuthError):
        _client().fetch_data("DF_X")
    assert len(rsps.calls) == 0


def test_token_then_data_request(rsps, clock) -> None:
    _token(rsps)
    rsps.get(DATA_URL, body="<xml/>")
    assert _client().fetch_data("DF_X") == "<xml/>"
    post, get = rsps.calls[0], rsps.calls[1]
    assert post.request.method == "POST" and post.request.url == TOKEN_URL
    form = {k: v[0] for k, v in parse_qs(post.request.body).items()}
    assert form == {"grant_type": "password", "client_id": "nsi-ws-consumer", "api_key": FAKE_KEY}
    assert get.request.url == DATA_URL
    assert get.request.headers["Authorization"] == "Bearer tok1"
    assert get.request.headers["Accept"] == ACCEPT
    assert get.request.headers["User-Agent"].startswith(f"tuik-python/{_version.__version__}")


def test_custom_key_in_url(rsps, clock) -> None:
    _token(rsps)
    rsps.get(f"{DATA_BASE}/TR,DF_X,1.0/TR.M.A+B", body="<xml/>")
    _client().fetch_data("DF_X", "TR.M.A+B")
    assert _data_gets(rsps)[0].request.url.endswith("/TR,DF_X,1.0/TR.M.A+B")


def test_token_reused_within_expiry(rsps, clock) -> None:
    _token(rsps)
    rsps.get(DATA_URL, body="a")
    rsps.get(DATA_URL, body="b")
    c = _client()
    c.fetch_data("DF_X")
    c.fetch_data("DF_X")
    assert len(_token_posts(rsps)) == 1


def test_token_renewed_when_near_expiry(rsps, clock) -> None:
    _token(rsps, "tok1")
    _token(rsps, "tok2")
    rsps.get(DATA_URL, body="a")
    rsps.get(DATA_URL, body="b")
    c = _client()
    c.fetch_data("DF_X")
    clock.now += 275
    c.fetch_data("DF_X")
    assert len(_token_posts(rsps)) == 2
    assert _data_gets(rsps)[1].request.headers["Authorization"] == "Bearer tok2"


def test_data_401_refreshes_token_once(rsps, clock) -> None:
    _token(rsps, "tok1")
    _token(rsps, "tok2")
    rsps.get(DATA_URL, status=401, body="")
    rsps.get(DATA_URL, body="ok")
    assert _client().fetch_data("DF_X") == "ok"
    assert len(_token_posts(rsps)) == 2


def test_data_401_twice_raises_auth_error(rsps, clock) -> None:
    _token(rsps, "tok1")
    _token(rsps, "tok2")
    rsps.get(DATA_URL, status=401, body="")
    rsps.get(DATA_URL, status=401, body="")
    with pytest.raises(TuikAuthError):
        _client().fetch_data("DF_X")


@pytest.mark.parametrize("status", [400, 401])
def test_rejected_key_raises_auth_error(rsps, clock, status) -> None:
    rsps.post(TOKEN_URL, status=status, json={"error": "invalid_grant"})
    with pytest.raises(TuikAuthError, match="rejected"):
        _client().fetch_data("DF_X")
    assert len(_data_gets(rsps)) == 0


def _assert_no_key(exc: BaseException) -> None:
    for text in (str(exc), repr(exc), str(exc.__cause__), str(exc.__context__)):
        assert FAKE_KEY not in text


def test_key_never_in_errors_rejected(rsps, clock) -> None:
    rsps.post(TOKEN_URL, status=401, body=f"bad key {FAKE_KEY}")
    with pytest.raises(TuikAuthError) as info:
        _client().fetch_data("DF_X")
    _assert_no_key(info.value)


def test_key_never_in_errors_token_5xx(rsps, clock) -> None:
    for _ in range(5):
        rsps.post(TOKEN_URL, status=500, body=f"echo {FAKE_KEY}")
    with pytest.raises(TuikConnectionError) as info:
        _client().fetch_data("DF_X")
    _assert_no_key(info.value)


def test_key_never_in_errors_network(rsps, clock) -> None:
    for _ in range(5):
        rsps.post(TOKEN_URL, body=requests.ConnectionError(f"failed body api_key={FAKE_KEY}"))
    with pytest.raises(TuikConnectionError) as info:
        _client().fetch_data("DF_X")
    _assert_no_key(info.value)


def test_key_and_token_not_in_repr(rsps, clock) -> None:
    _token(rsps)
    rsps.get(DATA_URL, body="x")
    c = _client()
    c.fetch_data("DF_X")
    assert FAKE_KEY not in repr(c) and "tok1" not in repr(c)


def test_min_interval_between_data_requests(rsps, clock) -> None:
    _token(rsps)
    for _ in range(3):
        rsps.get(DATA_URL, body="x")
    c = SdmxClient(backoff=(0, 0, 0, 0))
    starts: list[float] = []
    real_send = c._session.send

    def send(request, **kw):
        if request.method == "GET":
            starts.append(clock.now)
        return real_send(request, **kw)

    c._session.send = send  # type: ignore[method-assign]
    for _ in range(3):
        c.fetch_data("DF_X")
    assert len(starts) == 3
    assert all(b - a >= 12.5 for a, b in itertools.pairwise(starts))
    assert starts[0] == 1000.0  # the token request adds no delay


def test_truncated_body_retried(rsps, clock) -> None:
    _token(rsps)
    rsps.get(DATA_URL, body=requests.exceptions.ChunkedEncodingError("truncated"))
    rsps.get(DATA_URL, body="full")
    assert _client().fetch_data("DF_X") == "full"


def test_403_raises_connection_error(rsps, clock) -> None:
    _token(rsps)
    rsps.get(DATA_URL, status=403, body="")
    with pytest.raises(TuikConnectionError, match="403"):
        _client().fetch_data("DF_X")


def test_token_not_written_to_cache(rsps, clock, tmp_cache: Path) -> None:
    _token(rsps)
    rsps.get(DATA_URL, body="x")
    _client().fetch_data("DF_X")
    for f in tmp_cache.rglob("*"):
        if f.is_file():
            text = f.read_text(encoding="utf-8", errors="replace")
            assert "tok1" not in text and FAKE_KEY not in text


def test_auth_error_not_connection_error() -> None:
    assert not issubclass(TuikAuthError, TuikConnectionError)


def test_shared_client_is_lazy_singleton(monkeypatch) -> None:
    monkeypatch.setattr(_sdmx, "_CLIENT", None)
    assert _sdmx._client() is _sdmx._client()


def _traceback_with_locals(exc: BaseException) -> str:
    import traceback

    return "".join(traceback.TracebackException.from_exception(exc, capture_locals=True).format())


@pytest.mark.parametrize("case", ["rejected", "5xx", "network", "bad-json"])
def test_key_not_in_traceback_locals(rsps, clock, case) -> None:
    if case == "rejected":
        rsps.post(TOKEN_URL, status=401, body="")
    elif case == "5xx":
        for _ in range(5):
            rsps.post(TOKEN_URL, status=500, body="")
    elif case == "network":
        for _ in range(5):
            rsps.post(TOKEN_URL, body=requests.ConnectionError("down"))
    else:
        rsps.post(TOKEN_URL, body="not json")
    with pytest.raises((TuikAuthError, TuikConnectionError, TuikResponseError)) as info:
        _client().fetch_data("DF_X")
    assert FAKE_KEY not in _traceback_with_locals(info.value)


def test_token_redirect_not_followed(rsps, clock) -> None:
    rsps.assert_all_requests_are_fired = False
    rsps.post(TOKEN_URL, status=307, headers={"Location": "https://evil.example/token"})
    rsps.post("https://evil.example/token", json={"access_token": "x", "expires_in": 300})
    with pytest.raises(TuikResponseError, match="307"):
        _client().fetch_data("DF_X")
    assert all(c.request.url == TOKEN_URL for c in rsps.calls)


def test_parallel_calls_are_serialized(monkeypatch) -> None:
    import threading
    import time as real_time

    starts: list[float] = []
    with responses.RequestsMock() as r:
        r.post(TOKEN_URL, json={"access_token": "tok1", "expires_in": 300})

        def slow(request):
            starts.append(real_time.monotonic())
            real_time.sleep(0.05)
            return (200, {}, "x")

        r.add_callback(responses.GET, DATA_URL, callback=slow)
        c = SdmxClient(min_interval=0.3, backoff=(0, 0, 0, 0))
        threads = [threading.Thread(target=c.fetch_data, args=("DF_X",)) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    assert len(starts) == 2
    assert abs(starts[1] - starts[0]) >= 0.3


def test_version_in_url(rsps, clock) -> None:
    # 50 TÜİK dataflows are at 1.1 or 1.2; a hardcoded 1.0 gets HTTP 404 for them
    _token(rsps)
    rsps.get(f"{DATA_BASE}/TR,DF_X,1.2/all", body="<xml/>")
    _client().fetch_data("DF_X", version="1.2")
    assert _data_gets(rsps)[0].request.url.endswith("/TR,DF_X,1.2/all")


def test_token_5xx_message_suggests_checking_key(rsps, clock) -> None:
    # TÜİK answers an invalid key with HTTP 500 instead of 401
    for _ in range(5):
        rsps.post(TOKEN_URL, status=500, json={"error": "unknown_error"})
    with pytest.raises(TuikConnectionError, match="TUIK_API_KEY"):
        _client().fetch_data("DF_X")


def test_token_without_access_token_retried(rsps, clock) -> None:
    rsps.post(TOKEN_URL, status=200, json={"token_type": "Bearer"})
    _token(rsps)
    rsps.get(DATA_URL, body="<xml/>")
    assert _client().fetch_data("DF_X") == "<xml/>"


def test_token_never_has_access_token_raises(rsps, clock) -> None:
    for _ in range(5):
        rsps.post(TOKEN_URL, status=200, json={"token_type": "Bearer"})
    with pytest.raises(TuikConnectionError, match="access_token"):
        _client().fetch_data("DF_X")
    assert len(_data_gets(rsps)) == 0


def test_404_message_explains_missing_dataflow(rsps, clock) -> None:
    _token(rsps)
    rsps.get(DATA_URL, status=404, body="")
    with pytest.raises(TuikResponseError, match="version.*no data"):
        _client().fetch_data("DF_X")


def test_response_error_suggests_remedy(rsps, clock) -> None:
    _token(rsps)
    rsps.get(DATA_URL, status=418, body="")
    with pytest.raises(TuikResponseError, match="pip install -U tuik"):
        _client().fetch_data("DF_X")
