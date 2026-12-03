"""Polite HTTP client for the TÜİK population portal (nip.tuik.gov.tr)."""

import json
import os
import time
from typing import Any

import requests
from tqdm import tqdm

from tuik._version import __version__
from tuik.errors import TuikConnectionError, TuikResponseError

BASE = "https://nip.tuik.gov.tr"
MIGRATION_PAGE = BASE + "/?value=IllerArasiGoc"
MIGRATION_URL = BASE + "/Home/IlYilIcGocIllerArasiForTable"
INFO_URL = BASE + "/Home/GetInformation"
YEARS_URL = BASE + "/Home/GetYears"
PAGE_SIZE = 10000
TIMEOUT = (10, 180)
USER_AGENT = f"tuik-python/{__version__} (+https://github.com/ardaggec17-byte/tuik)"
_ISSUES = "TÜİK may have changed this service; please open an issue at https://github.com/ardaggec17-byte/tuik/issues"


def _bad(url: str, problem: str) -> TuikResponseError:
    return TuikResponseError(f"{problem} (from {url}). {_ISSUES}")


class NipClient:
    """Sequential, retrying client; never issues parallel requests.

    Every request (page visits, pages, retries) starts at least ``min_interval``
    seconds after the previous response completed. ``page_delay`` is a
    backward-compatible alias of ``min_interval``.
    """

    def __init__(
        self,
        session: requests.Session | None = None,
        retries: int = 5,
        min_interval: float = 1.0,
        backoff: tuple[float, ...] = (1, 2, 4, 8),
        page_delay: float | None = None,
    ) -> None:
        self._session = session or requests.Session()
        self._session.headers.update(
            {"X-Requested-With": "XMLHttpRequest", "User-Agent": USER_AGENT}
        )
        self._retries = max(1, retries)
        self._min_interval = min_interval if page_delay is None else page_delay
        self._backoff = backoff
        self._visited: set[str] = set()
        self._last: float | None = None  # time.monotonic() when the last response completed

    def _backoff_for(self, attempt: int) -> float:
        if not self._backoff:
            return 0.0
        return float(self._backoff[min(attempt, len(self._backoff) - 1)])

    def _pause(self, attempt: int) -> None:
        """Sleep for the retry backoff or the remaining gap, whichever is longer."""
        delay = self._backoff_for(attempt - 1) if attempt else 0.0
        if self._last is not None:
            delay = max(delay, self._last + self._min_interval - time.monotonic())
        if delay > 0:
            time.sleep(delay)

    def _request(
        self, method: str, url: str, data: dict[str, Any] | list[tuple[str, str]] | None = None
    ) -> str:
        last: Exception | None = None
        for attempt in range(self._retries):
            self._pause(attempt)
            try:
                resp = self._session.request(method, url, data=data, timeout=TIMEOUT)
            except requests.RequestException as exc:
                last = exc
                continue
            finally:
                self._last = time.monotonic()
            if resp.status_code == 403:
                raise TuikConnectionError(f"HTTP 403 (access refused) from {url}")
            if resp.status_code == 429 or resp.status_code >= 500:
                last = requests.HTTPError(f"HTTP {resp.status_code}")
                continue
            if resp.status_code >= 400:
                raise _bad(url, f"HTTP {resp.status_code}")
            if "charset" not in resp.headers.get("Content-Type", "").lower():
                resp.encoding = "utf-8"
            return resp.text
        raise TuikConnectionError(f"Could not reach {url} after {self._retries} attempts: {last}")

    def _visit(self, page: str) -> None:
        if page not in self._visited:
            self._request("GET", page)
            self._visited.add(page)

    def fetch_json_file(self, url: str) -> str:
        """Download a static file (no cookie visit); the caller parses and validates it."""
        return self._request("GET", url)

    def fetch_migration(self, progress: bool = True) -> list[dict[str, Any]]:
        """Download every row of the inter-provincial migration table."""
        return self.fetch_json_table(
            MIGRATION_URL,
            "IllerArasiGoc",
            {"alanIlAdi": "Hepsi", "verenIlAdi": "Hepsi"},
            progress=progress,
            desc="TÜİK migration",
        )

    def fetch_json_table(
        self,
        url: str,
        page: str,
        form: dict[str, str],
        progress: bool = True,
        desc: str = "TÜİK",
    ) -> list[dict[str, Any]]:
        """Download every row of a paged DataTables JSON service.

        ``page`` is the portal page used for the session cookie; ``form`` holds the
        service-specific fields (paging fields are added here).
        """
        self._visit(f"{BASE}/?value={page}")
        disabled = (not progress) or os.environ.get("TUIK_PROGRESS") == "0"
        rows: list[dict[str, Any]] = []
        total: int | None = None
        bar = tqdm(total=None, disable=disabled, unit="page", desc=desc)
        try:
            while total is None or len(rows) < total:
                payload = self._json_page(url, form, len(rows))
                if total is not None and payload["recordsTotal"] != total:
                    raise _bad(
                        url,
                        f"recordsTotal changed between pages ({total} -> "
                        f"{payload['recordsTotal']})",
                    )
                total = payload["recordsTotal"]
                data = payload["data"]
                if not data and len(rows) < total:
                    raise _bad(url, "Empty page before reaching recordsTotal")
                rows.extend(data)
                bar.total = -(-total // PAGE_SIZE)
                bar.update(1)
        finally:
            bar.close()
        if len(rows) != total:
            raise _bad(url, f"Received {len(rows)} rows but recordsTotal is {total}")
        return rows

    def _json_page(self, url: str, form: dict[str, str], start: int) -> dict[str, Any]:
        text = self._request(
            "POST",
            url,
            data={
                "draw": 1,
                "start": start,
                "length": PAGE_SIZE,
                **form,
                "search[value]": "",
            },
        )
        try:
            payload = json.loads(text)
        except ValueError:
            raise _bad(url, "Response is not JSON") from None
        if (
            not isinstance(payload, dict)
            or not isinstance(payload.get("data"), list)
            or not isinstance(payload.get("recordsTotal"), int)
            or isinstance(payload.get("recordsTotal"), bool)
        ):
            raise _bad(url, "JSON lacks a list 'data' or integer 'recordsTotal'")
        return payload

    def fetch_years(self, page: str, sex: int) -> list[int]:
        """Return the available years (ascending) for a names page."""
        self._visit(f"{BASE}/?value={page}")
        text = self._request(
            "POST",
            YEARS_URL,
            data=[("name", page), ("value[]", ""), ("value[]", str(sex))],
        )
        try:
            payload = json.loads(text)
        except ValueError:
            raise _bad(YEARS_URL, "Response is not JSON") from None
        data = payload.get("data") if isinstance(payload, dict) else None
        if (
            not isinstance(data, list)
            or not data
            or not all(isinstance(y, int) and not isinstance(y, bool) for y in data)
        ):
            raise _bad(YEARS_URL, "JSON lacks a non-empty list of integer years in 'data'")
        return sorted(data)

    def fetch_table(self, page: str, value: str = "", name: str | None = None) -> str:
        """Return the raw HTML fragment for a table.

        ``page`` is the portal page used for the session cookie; ``name`` is the
        dataset name posted to the service (defaults to ``page``).
        """
        dataset = name or page
        self._visit(f"{BASE}/?value={page}")
        html = self._request("POST", INFO_URL, data={"status": 1, "name": dataset, "value": value})
        if "<table" not in html.lower():
            raise _bad(INFO_URL, f"Response for {dataset!r} contains no <table>")
        return html
