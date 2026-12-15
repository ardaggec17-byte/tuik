"""Tests for the download progress line (``tuik._progress``) and its use."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
import responses

import tuik
from tuik import _progress, _sdmx
from tuik._progress import Progress
from tuik._sdmx import DATA_BASE, KEY_ENV, TOKEN_URL, SdmxClient


class Tty(io.StringIO):
    def isatty(self) -> bool:
        return True


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_progress_silent_before_delay() -> None:
    out, clock = Tty(), Clock()
    bar = Progress("DF_X", None, stream=out, clock=clock)
    bar.update(5_000_000)
    clock.now = 1.9
    bar.update(5_000_000)
    bar.close()
    assert out.getvalue() == ""


def test_progress_writes_megabytes_and_percent() -> None:
    out, clock = Tty(), Clock()
    bar = Progress("DF_X", 20_000_000, stream=out, clock=clock)
    clock.now = 2.5
    bar.update(7_400_000)
    assert out.getvalue().endswith("\rDF_X: 7.4 MB (37%)")
    bar.update(12_600_000)
    bar.close()
    assert out.getvalue().endswith("\rDF_X: 20.0 MB (100%) done\n")


def test_progress_without_total_shows_megabytes() -> None:
    out, clock = Tty(), Clock()
    bar = Progress("DF_X", None, stream=out, clock=clock)
    clock.now = 3.0
    bar.update(48_200_000)
    assert out.getvalue() == "\rDF_X: 48.2 MB"


def test_progress_silent_when_not_tty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(__import__("sys").modules, "ipykernel", raising=False)
    out, clock = io.StringIO(), Clock()
    bar = Progress("DF_X", None, stream=out, clock=clock)
    clock.now = 10.0
    bar.update(1_000_000)
    bar.close()
    assert out.getvalue() == ""


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, tmp_cache: Path) -> SdmxClient:
    monkeypatch.setenv(KEY_ENV, "sk-test-NOT-REAL")
    c = SdmxClient(min_interval=0, backoff=(0, 0, 0, 0))
    monkeypatch.setattr(_sdmx, "_CLIENT", c)
    return c


BODY = "<x>Türkiye İşsizlik Ğ</x>" * 1000


def test_fetch_data_with_progress_returns_same_text(client: SdmxClient) -> None:
    url = f"{DATA_BASE}/TR,DF_X,1.0/all"
    with responses.RequestsMock() as rsps:
        rsps.post(TOKEN_URL, json={"access_token": "t", "expires_in": 300})
        rsps.get(url, body=BODY.encode("utf-8"), content_type="application/xml")
        assert client.fetch_data("DF_X", "all", "1.0", progress=True) == BODY
        rsps.get(url, body=BODY.encode("utf-8"), content_type="application/xml")
        assert client.fetch_data("DF_X", "all", "1.0") == BODY


def test_fetch_data_progress_creates_bar(
    client: SdmxClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    made: list[str] = []
    real = _progress.Progress
    monkeypatch.setattr(
        _progress, "Progress", lambda label, total, **kw: made.append(label) or real(label, total)
    )
    url = f"{DATA_BASE}/TR,DF_X,1.0/all"
    with responses.RequestsMock() as rsps:
        rsps.post(TOKEN_URL, json={"access_token": "t", "expires_in": 300})
        rsps.get(url, body=BODY)
        client.fetch_data("DF_X", "all", "1.0", progress=True)
        rsps.get(url, body=BODY)
        client.fetch_data("DF_X", "all", "1.0", progress=False)
    assert made == ["DF_X"]


class Recorder:
    def __init__(self) -> None:
        self.progress: list[bool] = []

    def fetch_data(
        self,
        dataflow: str,
        key: str = "all",
        version: str = "1.0",
        *,
        progress: bool = False,
        compact: bool = False,
    ) -> str:
        self.progress.append(progress)
        return (Path(__file__).parent / "fixtures" / "sdmx_data" / "annual.xml").read_text(
            encoding="utf-8"
        )

    def fetch_structure(self, dsd: str, version: str) -> str:
        path = Path(__file__).parent / "fixtures" / "sdmx_struct" / "DSD_TARIM_KUMES_HAY.xml"
        return path.read_text(encoding="utf-8")


def test_sdmx_table_passes_progress(tmp_cache: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rec = Recorder()
    monkeypatch.setattr(_sdmx, "_CLIENT", rec)
    tuik.sdmx_table("DF_KUMES_HAYVANCILIK_KULUCKAHANE")
    tuik.sdmx_table("DF_KUMES_HAYVANCILIK_KULUCKAHANE", progress=False, refresh=True)
    assert rec.progress == [True, False]
