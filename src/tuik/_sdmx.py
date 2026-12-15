"""Client and parser for TÜİK's key-based SDMX web service (nsiws.tuik.gov.tr).

Every user brings their own free API key in the ``TUIK_API_KEY`` environment
variable. The key is read only when a download is needed and never appears in
messages, reprs or files; the access token lives in memory only.
"""

from __future__ import annotations

import math
import os
import re
import threading
import time
import xml.etree.ElementTree as ET
from collections.abc import Collection, Iterable, Iterator

import pandas as pd
import requests

from tuik import _progress
from tuik._http import TIMEOUT, USER_AGENT
from tuik.errors import ISSUES_HINT, TuikAuthError, TuikConnectionError, TuikResponseError

TOKEN_URL = "https://giris.tuik.gov.tr/realms/web/protocol/openid-connect/token"
DATA_BASE = "https://nsiws.tuik.gov.tr/rest/data"
ACCEPT = "application/vnd.sdmx.genericdata+xml;version=2.1"
# The same data in about a third of the bytes; TÜİK does not compress its answers.
COMPACT_ACCEPT = "application/vnd.sdmx.structurespecificdata+xml;version=2.1"
STRUCT_BASE = "https://nsiws.tuik.gov.tr/rest/datastructure"
CONSTRAINT_BASE = "https://nsiws.tuik.gov.tr/rest/availableconstraint"
FLOWS_URL = "https://nsiws.tuik.gov.tr/rest/dataflow/TR/all/latest"
STRUCT_NAMES_URL = f"{STRUCT_BASE}/TR/all/latest?detail=allstubs"
STRUCT_ACCEPT = "application/vnd.sdmx.structure+xml;version=2.1"
KEY_ENV = "TUIK_API_KEY"
# With 6 s TÜİK stopped answering at the fifth request in a row (measured 2026-12-16).
MIN_INTERVAL = 12.5
_RENEW_MARGIN = 30.0
README_URL = "https://github.com/ardaggec17-byte/tuik#api-key"
_ISSUES = ISSUES_HINT

MISSING_KEY_MESSAGE = f"""\
tuik's SDMX tables (inflation(), unemployment() and tuik.get("DF_…")) need your own free TÜİK API key in the {KEY_ENV} environment variable.

1. Create an account at https://veriportali.tuik.gov.tr and sign in.
2. On the "Kullanıcı Bilgileri" (user details) page, verify your phone by SMS and generate an API key.
   Without a Turkish phone number, write to info@tuik.gov.tr to request access.
3. Set the variable, then restart Python:
   Windows (PowerShell): [Environment]::SetEnvironmentVariable("{KEY_ENV}", "<your key>", "User")
   macOS / Linux:        export {KEY_ENV}="<your key>"   (add it to ~/.bashrc or ~/.zshrc)
   Colab / Jupyter:      import os; os.environ["{KEY_ENV}"] = "<your key>"  (do not share the notebook with the key in it)

Never paste your key into code you share. Details: {README_URL}"""


class NotFound(TuikResponseError):
    """HTTP 404: no such table or version, or no data for the series asked for."""


class SdmxClient:
    """Sequential, retrying client for the SDMX data service.

    Data requests start at least ``min_interval`` seconds after the previous data
    response completed; the service stops answering clients that call it faster.
    """

    def __init__(
        self,
        session: requests.Session | None = None,
        retries: int = 5,
        min_interval: float = MIN_INTERVAL,
        backoff: tuple[float, ...] = (1, 2, 4, 8),
    ) -> None:
        self._session = session or requests.Session()
        self._session.headers.update({"User-Agent": USER_AGENT})
        self._retries = max(1, retries)
        self._min_interval = min_interval
        self._backoff = backoff
        self._token: str | None = None
        self._expires = 0.0
        self._last: float | None = None
        self._lock = threading.Lock()  # one request at a time, also across threads

    def __repr__(self) -> str:
        return f"SdmxClient(min_interval={self._min_interval}, token={'set' if self._token else 'none'})"

    def _wait(self, attempt: int, paced: bool) -> None:
        delay = 0.0
        if attempt and self._backoff:
            delay = float(self._backoff[min(attempt - 1, len(self._backoff) - 1)])
        if paced and self._last is not None:
            delay = max(delay, self._last + self._min_interval - time.monotonic())
        if delay > 0:
            time.sleep(delay)

    def _post_token(self) -> tuple[int, object, str]:
        """POST the key once; return ``(status, parsed JSON or None, failure name)``.

        The key exists only in this frame, which never raises: callers raise, so no
        traceback (even one that captures local variables) holds the key. Redirects
        are not followed, so the key is never sent to another host.
        """
        form = {
            "grant_type": "password",
            "client_id": "nsi-ws-consumer",
            "api_key": (os.environ.get(KEY_ENV) or "").strip(),
        }
        try:
            resp = self._session.post(TOKEN_URL, data=form, timeout=TIMEOUT, allow_redirects=False)
        except requests.RequestException as exc:
            return 0, None, type(exc).__name__  # never the message: it may echo the form
        status = resp.status_code
        doc: object = None
        if status < 300:
            try:
                doc = resp.json()
            except ValueError:
                doc = None
        return status, doc, ""

    def _fetch_token(self) -> None:
        if not (os.environ.get(KEY_ENV) or "").strip():
            raise TuikAuthError(MISSING_KEY_MESSAGE)
        failure = ""
        for attempt in range(self._retries):
            self._wait(attempt, paced=False)
            status, doc, network = self._post_token()
            if network:
                failure = network
                continue
            if status in (400, 401):
                raise TuikAuthError(
                    f"TÜİK rejected the API key in {KEY_ENV}. Check that it is copied completely "
                    f"and is still valid on the Veri Portalı 'Kullanıcı Bilgileri' page. {README_URL}"
                )
            if status == 403:
                raise TuikConnectionError(f"HTTP 403 (access refused) from {TOKEN_URL}")
            if status == 429 or status >= 500:
                failure = f"HTTP {status}"
                continue
            if status >= 300:
                raise TuikResponseError(f"HTTP {status} from {TOKEN_URL}. {_ISSUES}")
            token = doc.get("access_token") if isinstance(doc, dict) else None
            expires = doc.get("expires_in", 300) if isinstance(doc, dict) else None
            if not isinstance(token, str) or not token or not isinstance(expires, (int, float)):
                failure = "token response without 'access_token'"
                continue
            self._token = token
            self._expires = time.monotonic() + float(expires)
            return
        hint = ""
        if failure.startswith("HTTP 5"):
            # TÜİK answers an invalid or expired key with HTTP 500, not 401
            hint = f" If this persists, check that the key in {KEY_ENV} is valid."
        raise TuikConnectionError(
            f"Could not reach {TOKEN_URL} after {self._retries} attempts: {failure}.{hint}"
        )

    def _bearer(self) -> str:
        if self._token is None or time.monotonic() > self._expires - _RENEW_MARGIN:
            self._fetch_token()
        assert self._token is not None
        return self._token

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
        """Return the SDMX-ML 2.1 Generic XML for ``dataflow`` and series ``key``.

        ``version`` is the dataflow's version; most TÜİK dataflows are 1.0, some are
        1.1 or 1.2, and a wrong version gets HTTP 404. ``progress`` shows a progress
        line on stderr for downloads that take a while. ``years`` (first, last; either
        may be None) asks TÜİK only for those years. ``compact`` asks for the much
        smaller structure-specific XML instead (``parse_any`` reads both).
        """
        with self._lock:
            url = f"{DATA_BASE}/TR,{dataflow},{version}/{key}" + period_query(years)
            accept = COMPACT_ACCEPT if compact else ACCEPT
            return self._get(url, accept, progress=dataflow if progress else None)

    def fetch_structure(self, dsd: str, version: str) -> str:
        """Return the SDMX-ML 2.1 structure of ``dsd`` with its codelists and concepts."""
        url = f"{STRUCT_BASE}/TR/{dsd}/{version}?references=children"
        with self._lock:
            return self._get(url, STRUCT_ACCEPT)

    def fetch_constraint(self, dataflow: str, version: str) -> str:
        """Return the codes ``dataflow`` uses in each dimension (an SDMX content constraint)."""
        url = f"{CONSTRAINT_BASE}/TR,{dataflow},{version}/all/all/all"
        with self._lock:
            return self._get(url, "application/xml")

    def fetch_dataflows(self) -> str:
        """Return the list of all of TÜİK's SDMX tables, with titles and structures."""
        with self._lock:
            return self._get(FLOWS_URL, STRUCT_ACCEPT)

    def fetch_structure_names(self) -> str:
        """Return the names of all of TÜİK's data structures."""
        with self._lock:
            return self._get(STRUCT_NAMES_URL, STRUCT_ACCEPT)

    def _get(self, url: str, accept: str, progress: str | None = None) -> str:
        renewed = False
        last = ""
        attempt = 0
        while attempt < self._retries:
            token = self._bearer()
            self._wait(attempt, paced=True)
            try:
                resp = self._session.get(
                    url,
                    headers={"Authorization": f"Bearer {token}", "Accept": accept},
                    timeout=TIMEOUT,
                    stream=progress is not None,
                )
                if resp.status_code >= 400:
                    body = ""
                elif progress is None:
                    body = resp.text
                else:
                    body = _read(resp, progress)
            except requests.RequestException as exc:
                last = type(exc).__name__
                attempt += 1
                continue
            finally:
                self._last = time.monotonic()
            if resp.status_code == 401:
                if renewed:
                    raise TuikAuthError(
                        f"TÜİK refused the access token for {url} twice; check {KEY_ENV}. {README_URL}"
                    )
                renewed = True
                self._token = None
                continue
            if resp.status_code == 403:
                raise TuikConnectionError(f"HTTP 403 (access refused) from {url}")
            if resp.status_code == 429 or resp.status_code >= 500:
                last = f"HTTP {resp.status_code}"
                attempt += 1
                continue
            if resp.status_code == 404:
                raise NotFound(
                    f"HTTP 404 from {url}: TÜİK has no such dataflow or version, or has "
                    f"published no data for it. Check the dataflow id and version. {_ISSUES}"
                )
            if resp.status_code >= 400:
                raise TuikResponseError(f"HTTP {resp.status_code} from {url}. {_ISSUES}")
            return body
        raise TuikConnectionError(f"Could not reach {url} after {self._retries} attempts: {last}")


def period_query(years: tuple[int | None, int | None] | None) -> str:
    """``?startPeriod=…&endPeriod=…`` for the years given, or ""."""
    first, last = years or (None, None)
    parts = [f"startPeriod={first}"] if first is not None else []
    parts += [f"endPeriod={last}"] if last is not None else []
    return "?" + "&".join(parts) if parts else ""


def _read(resp: requests.Response, label: str) -> str:
    """The body of a streamed response, with a progress line while it downloads."""
    size = resp.headers.get("Content-Length", "")
    plain = not resp.headers.get("Content-Encoding")  # else the length is compressed bytes
    bar = _progress.Progress(label, int(size) if size.isdigit() and plain else None)
    chunks = []
    try:
        for chunk in resp.iter_content(chunk_size=262144):
            chunks.append(chunk)
            bar.update(len(chunk))
    finally:
        bar.close()
    return b"".join(chunks).decode(resp.encoding or "utf-8", errors="replace")


# --- parsing ---------------------------------------------------------------

_MESSAGE = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message}"
_GENERIC = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/data/generic}"
_MONTH = re.compile(r"\d{4}-\d{2}")
_PERIOD = re.compile(r"\d{4}_\d{2}")
_RELEASE = "YAYIM_DONEMI"
_MISSING = ("", "NaN")

ParsedSeries = tuple[dict[str, str], dict[str, str | None]]
VaryKey = str | tuple[str, ...]


def _bad(url: str, problem: str) -> TuikResponseError:
    return TuikResponseError(f"{problem} (from {url}). {_ISSUES}")


def parse_generic(xml: str, url: str) -> list[ParsedSeries]:
    """Parse an SDMX-ML 2.1 Generic data message into ``(series key, {month: value})``.

    Values stay text; ``None`` marks an observation without ``ObsValue``.
    """
    head = xml[:4096]
    if "<!DOCTYPE" in head or "<!ENTITY" in xml:
        raise _bad(url, "SDMX response contains a DOCTYPE or ENTITY declaration")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise _bad(url, f"SDMX response is not well-formed XML ({exc})") from None
    if root.tag != _MESSAGE + "GenericData":
        raise _bad(url, f"expected an SDMX-ML 2.1 GenericData message, got <{root.tag}>")
    out: list[ParsedSeries] = []
    for series in root.iter(_GENERIC + "Series"):
        key_el = series.find(_GENERIC + "SeriesKey")
        key = {} if key_el is None else {v.get("id", ""): v.get("value", "") for v in key_el}
        obs: dict[str, str | None] = {}
        for o in series.iter(_GENERIC + "Obs"):
            dim = o.find(_GENERIC + "ObsDimension")
            time_ = None if dim is None else dim.get("value")
            if time_ is None:
                raise _bad(url, f"observation without TIME_PERIOD in series {key}")
            if not _MONTH.fullmatch(time_):
                raise _bad(url, f"TIME_PERIOD {time_!r} is not YYYY-MM in series {key}")
            if time_ in obs:
                raise _bad(url, f"month {time_} appears twice in series {key}")
            value = o.find(_GENERIC + "ObsValue")
            obs[time_] = None if value is None else value.get("value")
        out.append((key, obs))
    if not out:
        raise _bad(url, "SDMX response contains no series")
    return out


_ANY_PERIOD = re.compile(r"\d{4}(-(0[1-9]|1[0-2]|Q[1-4]|S[12]|W\d{2}))?")
_ANY_MISSING = ("", "NaN", "-")

Obs = tuple[str, float, dict[str, str]]
_RawObs = tuple[str | None, str | None, dict[str, str]]  # period, value, attributes
_RawSeries = tuple[dict[str, str], list[_RawObs]]


def _cells(values: Iterable[ET.Element] | None) -> dict[str, str]:
    return {} if values is None else {v.get("id", ""): v.get("value", "") for v in values}


def _generic_series(root: ET.Element) -> Iterator[_RawSeries]:
    for series in root.iter(_GENERIC + "Series"):
        rows: list[_RawObs] = []
        for o in series.iter(_GENERIC + "Obs"):
            dim, value = o.find(_GENERIC + "ObsDimension"), o.find(_GENERIC + "ObsValue")
            rows.append(
                (
                    None if dim is None else dim.get("value"),
                    None if value is None else value.get("value"),
                    _cells(o.find(_GENERIC + "Attributes")),
                )
            )
        yield _cells(series.find(_GENERIC + "SeriesKey")), rows


def _compact_series(root: ET.Element, dims: Collection[str] | None) -> Iterator[_RawSeries]:
    for series in root.iter("Series"):
        # Attributes of the whole series stand next to its key here.
        key = {k: v for k, v in series.attrib.items() if dims is None or k in dims}
        rows: list[_RawObs] = []
        for o in series.iter("Obs"):
            cells = dict(o.attrib)
            rows.append((cells.pop("TIME_PERIOD", None), cells.pop("OBS_VALUE", None), cells))
        yield key, rows


def parse_any(
    xml: str, url: str, dims: Collection[str] | None = None
) -> list[tuple[dict[str, str], list[Obs]]]:
    """Parse an SDMX-ML 2.1 data message, Generic or structure-specific, any period form.

    ``dims`` are the table's dimension ids, which tell a series' key from its other
    attributes in a structure-specific message.

    Returns ``(series key, [(period as published, value, observation attributes)])``;
    missing values (``NaN``, empty, ``-`` or no ``ObsValue``) become ``nan``.
    """
    if "<!DOCTYPE" in xml[:4096] or "<!ENTITY" in xml:
        raise _bad(url, "SDMX response contains a DOCTYPE or ENTITY declaration")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise _bad(url, f"SDMX response is not well-formed XML ({exc})") from None
    if root.tag == _MESSAGE + "GenericData":
        found = _generic_series(root)
    elif root.tag == _MESSAGE + "StructureSpecificData":
        found = _compact_series(root, dims)
    else:
        raise _bad(url, f"expected an SDMX-ML 2.1 data message, got <{root.tag}>")
    out: list[tuple[dict[str, str], list[Obs]]] = []
    for key, rows in found:
        obs: list[Obs] = []
        seen: dict[str, int] = {}
        for period, text, attrs in rows:
            if period is None or not _ANY_PERIOD.fullmatch(period):
                raise _bad(url, f"TIME_PERIOD {period!r} is not a known period in series {key}")
            value = math.nan if text is None or text.strip() in _ANY_MISSING else _number(text, url)
            if period not in seen:
                seen[period] = len(obs)
                obs.append((period, value, attrs))
                continue
            # TÜİK sometimes sends a period twice: a confidential observation
            # without a value and the published one. Keep the one with a value.
            i = seen[period]
            old = obs[i][1]
            if math.isnan(value) or value == old:
                continue
            if not math.isnan(old):
                raise _bad(url, f"period {period} appears twice in series {key}")
            obs[i] = (period, value, attrs)
        out.append((key, obs))
    if not out:
        raise _bad(url, "SDMX response contains no series")
    return out


def _number(text: str | None, url: str) -> float:
    if text is None or text.strip() in _MISSING:
        return math.nan
    try:
        return round(float(text), 10)
    except ValueError:
        raise _bad(url, f"observation value {text!r} is not a number") from None


def select(
    series: list[ParsedSeries], fixed: dict[str, str], vary: VaryKey, url: str
) -> dict[VaryKey, pd.Series]:
    """Keep series matching ``fixed``; return one float Series per ``vary`` value.

    Release periods (``YAYIM_DONEMI``) are merged per month: each month takes its
    value from the latest period that contains it.
    """
    dims = (vary,) if isinstance(vary, str) else vary
    grouped: dict[VaryKey, list[tuple[str, dict[str, str | None]]]] = {}
    for key, obs in series:
        if any(key.get(k) != v for k, v in fixed.items()):
            continue
        period = key.get(_RELEASE, "")
        if period and not _PERIOD.fullmatch(period):
            raise _bad(url, f"release period {_RELEASE}={period!r} is not YYYY_MM")
        values = tuple(key.get(d, "") for d in dims)
        group: VaryKey = values[0] if isinstance(vary, str) else values
        releases = grouped.setdefault(group, [])
        if any(p == period for p, _ in releases):
            raise _bad(url, f"series {group} appears twice in release period {period!r}")
        releases.append((period, obs))
    out: dict[VaryKey, pd.Series] = {}
    for group, releases in grouped.items():
        merged: dict[str, str | None] = {}
        for _, obs in sorted(releases, key=lambda r: r[0]):
            merged.update(obs)
        months = sorted(merged)
        index = pd.DatetimeIndex(pd.to_datetime([f"{m}-01" for m in months])).astype(
            "datetime64[ns]"
        )
        out[group] = pd.Series(
            [_number(merged[m], url) for m in months], index=index, dtype="float64"
        )
    return out


_CLIENT: SdmxClient | None = None
_CLIENT_LOCK = threading.Lock()


def _client() -> SdmxClient:
    """Lazily created shared SDMX client."""
    global _CLIENT
    with _CLIENT_LOCK:
        if _CLIENT is None:
            _CLIENT = SdmxClient()
        return _CLIENT
