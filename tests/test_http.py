import json
from pathlib import Path
from urllib.parse import parse_qs

import pytest
import requests
import responses

from tuik import _http, _version
from tuik._http import INFO_URL, MIGRATION_PAGE, MIGRATION_URL, NipClient
from tuik.errors import TuikConnectionError, TuikResponseError

FIXTURES = Path(__file__).parent / "fixtures"
TABLE_PAGE = _http.BASE + "/?value=CinsiyeteGoreNufus"


@pytest.fixture
def rsps():
    with responses.RequestsMock() as r:
        yield r


def _client(**kw):
    return NipClient(page_delay=0, backoff=(0, 0, 0, 0), **kw)


def _form(call):
    return {k: v[0] for k, v in parse_qs(call.request.body, keep_blank_values=True).items()}


def test_migration_pages(rsps, monkeypatch):
    monkeypatch.setattr(_http, "PAGE_SIZE", 2)
    rsps.get(MIGRATION_PAGE, body="<html></html>")
    rsps.post(MIGRATION_URL, json={"recordsTotal": 3, "data": [{"a": 1}, {"a": 2}]})
    rsps.post(MIGRATION_URL, json={"recordsTotal": 3, "data": [{"a": 3}]})
    rows = _client().fetch_migration(progress=False)
    assert [r["a"] for r in rows] == [1, 2, 3]
    posts = [c for c in rsps.calls if c.request.method == "POST"]
    assert len(posts) == 2
    first, second = _form(posts[0]), _form(posts[1])
    assert first["start"] == "0" and first["length"] == "2"
    assert second["start"] == "2"
    assert first["alanIlAdi"] == "Hepsi" and first["verenIlAdi"] == "Hepsi"
    assert first["draw"] == "1" and first["search[value]"] == ""


def test_migration_fixture_shape(rsps):
    page = json.loads((FIXTURES / "migration_page.json").read_text(encoding="utf-8"))
    page["recordsTotal"] = len(page["data"])
    rsps.get(MIGRATION_PAGE, body="")
    rsps.post(MIGRATION_URL, json=page)
    rows = _client().fetch_migration(progress=False)
    assert len(rows) == 3 and rows[0]["AlanIlAdi"] == "ADANA"


def test_cookie_get_once_per_page(rsps):
    rsps.get(MIGRATION_PAGE, body="")
    rsps.post(MIGRATION_URL, json={"recordsTotal": 1, "data": [{"a": 1}]})
    rsps.post(MIGRATION_URL, json={"recordsTotal": 1, "data": [{"a": 1}]})
    c = _client()
    c.fetch_migration(progress=False)
    c.fetch_migration(progress=False)
    assert sum(1 for x in rsps.calls if x.request.method == "GET") == 1


def test_sends_headers(rsps):
    rsps.get(TABLE_PAGE, body="")
    html = (FIXTURES / "population_turkiye.html").read_text(encoding="utf-8")
    rsps.post(INFO_URL, body=html)
    out = _client().fetch_table("CinsiyeteGoreNufus")
    assert "<table" in out
    req = rsps.calls[-1].request
    assert req.headers["X-Requested-With"] == "XMLHttpRequest"
    assert req.headers["User-Agent"].startswith(
        f"tuik-python/{_version.__version__} (+https://github.com/ardaggec17-byte/tuik)"
    )
    assert "status=1" in req.body and "name=CinsiyeteGoreNufus" in req.body


def test_retries_then_succeeds(rsps):
    rsps.get(TABLE_PAGE, body="")
    rsps.post(INFO_URL, status=503)
    rsps.post(INFO_URL, status=503)
    rsps.post(INFO_URL, body="<table></table>")
    assert "<table" in _client().fetch_table("CinsiyeteGoreNufus")
    assert sum(1 for c in rsps.calls if c.request.method == "POST") == 3


def test_gives_up(rsps):
    rsps.get(TABLE_PAGE, body="")
    for _ in range(5):
        rsps.post(INFO_URL, body=requests.ConnectionError("boom"))
    with pytest.raises(TuikConnectionError):
        _client().fetch_table("CinsiyeteGoreNufus")
    assert sum(1 for c in rsps.calls if c.request.method == "POST") == 5


def test_4xx_not_retried(rsps):
    rsps.get(TABLE_PAGE, body="")
    rsps.post(INFO_URL, status=404)
    with pytest.raises(TuikResponseError, match="GetInformation"):
        _client().fetch_table("CinsiyeteGoreNufus")
    assert sum(1 for c in rsps.calls if c.request.method == "POST") == 1


def test_html_instead_of_json(rsps):
    rsps.get(MIGRATION_PAGE, body="")
    rsps.post(MIGRATION_URL, body="<html>Bakım</html>")
    with pytest.raises(TuikResponseError, match="IlYilIcGocIllerArasiForTable") as e:
        _client().fetch_migration(progress=False)
    assert "https://github.com/ardaggec17-byte/tuik/issues" in str(e.value)


@pytest.mark.parametrize(
    "payload",
    [
        {"recordsTotal": 3},
        {"data": []},
        {"data": "x", "recordsTotal": 1},
        {"data": [], "recordsTotal": "3"},
    ],
)
def test_bad_json_shape(rsps, payload):
    rsps.get(MIGRATION_PAGE, body="")
    rsps.post(MIGRATION_URL, json=payload)
    with pytest.raises(TuikResponseError):
        _client().fetch_migration(progress=False)


def test_empty_page_before_total_raises(rsps):
    rsps.get(MIGRATION_PAGE, body="")
    rsps.post(MIGRATION_URL, json={"recordsTotal": 5, "data": []})
    with pytest.raises(TuikResponseError):
        _client().fetch_migration(progress=False)


def test_table_missing(rsps):
    rsps.get(TABLE_PAGE, body="")
    rsps.post(INFO_URL, body="<div>no table</div>")
    with pytest.raises(TuikResponseError, match="GetInformation"):
        _client().fetch_table("CinsiyeteGoreNufus")


def test_progress_env_disables(rsps, monkeypatch):
    monkeypatch.setenv("TUIK_PROGRESS", "0")
    rsps.get(MIGRATION_PAGE, body="")
    rsps.post(MIGRATION_URL, json={"recordsTotal": 1, "data": [{"a": 1}]})
    assert _client().fetch_migration() == [{"a": 1}]


def test_chunked_error_retried(rsps):
    rsps.get(TABLE_PAGE, body="")
    rsps.post(INFO_URL, body=requests.exceptions.ChunkedEncodingError("cut"))
    rsps.post(INFO_URL, body="<table></table>")
    assert "<table" in _client().fetch_table("CinsiyeteGoreNufus")
    assert sum(1 for c in rsps.calls if c.request.method == "POST") == 2


def test_timeout_retried(rsps):
    rsps.get(TABLE_PAGE, body="")
    rsps.post(INFO_URL, body=requests.Timeout("slow"))
    rsps.post(INFO_URL, body="<table></table>")
    assert "<table" in _client().fetch_table("CinsiyeteGoreNufus")


def test_persistent_5xx_gives_up(rsps):
    rsps.get(TABLE_PAGE, body="")
    for _ in range(5):
        rsps.post(INFO_URL, status=500)
    with pytest.raises(TuikConnectionError):
        _client().fetch_table("CinsiyeteGoreNufus")
    assert sum(1 for c in rsps.calls if c.request.method == "POST") == 5


def test_no_charset_decodes_utf8(rsps):
    rsps.get(TABLE_PAGE, body="")
    rsps.post(
        INFO_URL,
        body="<table><th>Yıl</th></table>".encode(),
        content_type="text/html",
    )
    assert "Yıl" in _client().fetch_table("CinsiyeteGoreNufus")


def test_migration_more_rows_than_total_raises(rsps):
    rsps.get(MIGRATION_PAGE, body="")
    rsps.post(MIGRATION_URL, json={"recordsTotal": 1, "data": [{"a": 1}, {"a": 2}]})
    with pytest.raises(TuikResponseError, match="recordsTotal"):
        _client().fetch_migration(progress=False)


def test_migration_total_changes_between_pages_raises(rsps, monkeypatch):
    monkeypatch.setattr(_http, "PAGE_SIZE", 2)
    rsps.get(MIGRATION_PAGE, body="")
    rsps.post(MIGRATION_URL, json={"recordsTotal": 4, "data": [{"a": 1}, {"a": 2}]})
    rsps.post(MIGRATION_URL, json={"recordsTotal": 3, "data": [{"a": 3}, {"a": 4}]})
    with pytest.raises(TuikResponseError, match="recordsTotal"):
        _client().fetch_migration(progress=False)


def test_fetch_table_name_differs_from_page(rsps):
    rsps.get(_http.BASE + "/?value=Dogum", body="")
    rsps.post(INFO_URL, body="<table></table>")
    out = _client().fetch_table("Dogum", name="CanliDogum")
    assert "<table" in out
    assert rsps.calls[0].request.url == _http.BASE + "/?value=Dogum"
    assert _form(rsps.calls[1])["name"] == "CanliDogum"


def test_403_is_connection_error(rsps):
    rsps.get(TABLE_PAGE, body="")
    rsps.post(INFO_URL, status=403)
    with pytest.raises(TuikConnectionError, match="HTTP 403"):
        _client().fetch_table("CinsiyeteGoreNufus")
    assert len(rsps.calls) == 2


def test_429_retried_then_succeeds(rsps):
    rsps.get(TABLE_PAGE, body="")
    rsps.post(INFO_URL, status=429)
    rsps.post(INFO_URL, status=429)
    rsps.post(INFO_URL, body="<table></table>")
    assert "<table" in _client().fetch_table("CinsiyeteGoreNufus")


def test_429_exhausted_is_connection_error(rsps):
    rsps.get(TABLE_PAGE, body="")
    for _ in range(5):
        rsps.post(INFO_URL, status=429)
    with pytest.raises(TuikConnectionError):
        _client().fetch_table("CinsiyeteGoreNufus")


NAMES_URL = _http.BASE + "/Home/IlYilBebekIsimForTable"
NAMES_PAGE = _http.BASE + "/?value=YeniDoganIsimleri"
YEARS_URL = _http.BASE + "/Home/GetYears"


def test_fetch_json_table_pages_and_form(rsps, monkeypatch):
    monkeypatch.setattr(_http, "PAGE_SIZE", 2)
    rsps.get(NAMES_PAGE, body="")
    rsps.post(NAMES_URL, json={"recordsTotal": 3, "data": [{"a": 1}, {"a": 2}]})
    rsps.post(NAMES_URL, json={"recordsTotal": 3, "data": [{"a": 3}]})
    form = {"ilAdi": "", "cinsiyet": "1", "yil": "2024"}
    rows = _client().fetch_json_table(NAMES_URL, "YeniDoganIsimleri", form, progress=False)
    assert [r["a"] for r in rows] == [1, 2, 3]
    posts = [c for c in rsps.calls if c.request.method == "POST"]
    first, second = _form(posts[0]), _form(posts[1])
    assert first["ilAdi"] == "" and first["cinsiyet"] == "1" and first["yil"] == "2024"
    assert first["draw"] == "1" and first["search[value]"] == ""
    assert first["start"] == "0" and first["length"] == "2" and second["start"] == "2"


def test_fetch_json_table_total_changes(rsps, monkeypatch):
    monkeypatch.setattr(_http, "PAGE_SIZE", 2)
    rsps.get(NAMES_PAGE, body="")
    rsps.post(NAMES_URL, json={"recordsTotal": 4, "data": [{"a": 1}, {"a": 2}]})
    rsps.post(NAMES_URL, json={"recordsTotal": 3, "data": [{"a": 3}, {"a": 4}]})
    with pytest.raises(TuikResponseError, match="recordsTotal"):
        _client().fetch_json_table(NAMES_URL, "YeniDoganIsimleri", {}, progress=False)


def test_fetch_years(rsps):
    rsps.get(NAMES_PAGE, body="")
    rsps.post(YEARS_URL, json={"data": [2025, 2024, 2018]})
    assert _client().fetch_years("YeniDoganIsimleri", 2) == [2018, 2024, 2025]
    call = next(c for c in rsps.calls if c.request.method == "POST")
    parsed = parse_qs(call.request.body, keep_blank_values=True)
    assert parsed["name"] == ["YeniDoganIsimleri"]
    assert parsed["value[]"] == ["", "2"]


@pytest.mark.parametrize(
    "payload",
    [{"data": []}, {"data": "x"}, {"data": [2024, "2023"]}, {"data": [True]}, {}, [2024]],
)
def test_fetch_years_bad(rsps, payload):
    rsps.get(NAMES_PAGE, body="")
    rsps.post(YEARS_URL, json=payload)
    with pytest.raises(TuikResponseError):
        _client().fetch_years("YeniDoganIsimleri", 1)


def test_fetch_years_not_json(rsps):
    rsps.get(NAMES_PAGE, body="")
    rsps.post(YEARS_URL, body="<html>")
    with pytest.raises(TuikResponseError, match="JSON"):
        _client().fetch_years("YeniDoganIsimleri", 1)


class _Clock:
    """Virtual clock: ``sleep`` advances time; each request takes ``latency`` seconds."""

    def __init__(self, latency: float = 0.25) -> None:
        self.now = 100.0
        self.latency = latency
        self.sleeps: list[float] = []
        self.starts: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds

    def reply(self, status: int, body: str):  # type: ignore[no-untyped-def]
        def callback(request):  # type: ignore[no-untyped-def]
            self.starts.append(self.now)
            self.now += self.latency
            return (status, {}, body)

        return callback


@pytest.fixture
def clock(monkeypatch):
    c = _Clock()
    monkeypatch.setattr(_http.time, "monotonic", c.monotonic)
    monkeypatch.setattr(_http.time, "sleep", c.sleep)
    return c


def test_every_request_spaced_one_second(rsps, clock, monkeypatch):
    monkeypatch.setattr(_http, "PAGE_SIZE", 2)
    page = "YeniDoganIsimleri"
    url = _http.BASE + "/Home/IlYilBebekIsimForTable"
    rsps.add_callback("GET", f"{_http.BASE}/?value={page}", callback=clock.reply(200, ""))
    rsps.add_callback("POST", _http.YEARS_URL, callback=clock.reply(200, '{"data": [2024]}'))
    for rows in ([{"a": 1}, {"a": 2}], [{"a": 3}]):
        body = json.dumps({"recordsTotal": 3, "data": rows})
        rsps.add_callback("POST", url, callback=clock.reply(200, body))
    c = NipClient()
    assert c.fetch_years(page, 1) == [2024]
    assert len(c.fetch_json_table(url, page, {}, progress=False)) == 3
    assert len(clock.starts) == 4  # visit, years, two pages (visit not repeated)
    gaps = [b - a for a, b in zip(clock.starts, clock.starts[1:])]
    assert all(g >= 1.0 for g in gaps)
    assert clock.sleeps == [1.0, 1.0, 1.0]  # one gap each, never 2.0 between pages


def test_first_request_does_not_sleep(rsps, clock):
    rsps.add_callback("GET", TABLE_PAGE, callback=clock.reply(200, ""))
    rsps.add_callback("POST", INFO_URL, callback=clock.reply(200, "<table></table>"))
    c = NipClient()
    c._visit(TABLE_PAGE)
    assert clock.sleeps == []
    c.fetch_table("CinsiyeteGoreNufus")
    assert clock.sleeps == [1.0]


def test_gap_measured_from_completion(rsps, clock):
    rsps.add_callback("GET", TABLE_PAGE, callback=clock.reply(200, ""))
    rsps.add_callback("POST", INFO_URL, callback=clock.reply(200, "<table></table>"))
    c = NipClient()
    c._visit(TABLE_PAGE)
    clock.now += 0.4  # caller work between requests counts towards the gap
    c.fetch_table("CinsiyeteGoreNufus")
    assert clock.sleeps == [pytest.approx(0.6)]


@pytest.mark.parametrize(("backoff", "expected"), [((0.5,), 1.0), ((2.0,), 2.0)])
def test_retry_sleeps_max_of_backoff_and_gap(rsps, clock, backoff, expected):
    rsps.add_callback("POST", INFO_URL, callback=clock.reply(500, ""))
    rsps.add_callback("POST", INFO_URL, callback=clock.reply(200, "<table></table>"))
    c = NipClient(backoff=backoff)
    c._visited.add(TABLE_PAGE)
    assert "<table" in c.fetch_table("CinsiyeteGoreNufus")
    assert clock.sleeps == [expected]


def test_page_delay_alias(rsps, clock, monkeypatch):
    monkeypatch.setattr(_http, "PAGE_SIZE", 1)
    rsps.add_callback("GET", MIGRATION_PAGE, callback=clock.reply(200, ""))
    for i in range(2):
        body = json.dumps({"recordsTotal": 2, "data": [{"a": i}]})
        rsps.add_callback("POST", MIGRATION_URL, callback=clock.reply(200, body))
    assert NipClient(page_delay=0).fetch_migration(progress=False) == [{"a": 0}, {"a": 1}]
    assert clock.sleeps == []
    assert NipClient(page_delay=2.5)._min_interval == 2.5
    assert NipClient()._min_interval == 1.0


GEO_FILE_URL = "https://cip.tuik.gov.tr/assets/geometri/nuts3.json"


def test_fetch_json_file_plain_get(rsps):
    rsps.get(GEO_FILE_URL, body='{"type": "FeatureCollection"}')
    assert _client().fetch_json_file(GEO_FILE_URL) == '{"type": "FeatureCollection"}'
    assert len(rsps.calls) == 1
    call = rsps.calls[0]
    assert call.request.method == "GET"
    assert call.request.headers["User-Agent"] == _http.USER_AGENT


def test_fetch_json_file_403_raises_connection_error(rsps):
    rsps.get(GEO_FILE_URL, status=403)
    with pytest.raises(TuikConnectionError, match="HTTP 403"):
        _client().fetch_json_file(GEO_FILE_URL)
