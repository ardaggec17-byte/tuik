"""Filters for TÜİK's SDMX tables: the codes a table uses, and the rows a user asks for.

TÜİK's ``availableconstraint`` answer lists, for every dimension, only the codes the
table actually has (its code lists hold many more). It is small and cached for 7 days.
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

from tuik import _cache, _sdmx
from tuik._sdmx import CONSTRAINT_BASE
from tuik.errors import ISSUES_HINT, TuikResponseError

__all__ = ["CACHE_DAYS", "Available", "available", "parse_constraint"]

CACHE_DAYS = 7
_MESSAGE = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message}"
_S = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure}"
_C = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/common}"

# Codes per dimension id (in TÜİK's order), and the first and last day with data.
Available = tuple[dict[str, list[str]], tuple[str, str] | None]


def _bad(url: str, problem: str) -> TuikResponseError:
    return TuikResponseError(f"{problem} (from {url}). {ISSUES_HINT}")


def parse_constraint(xml: str, url: str) -> Available:
    """Parse an SDMX-ML 2.1 ``availableconstraint`` answer."""
    if "<!DOCTYPE" in xml[:4096] or "<!ENTITY" in xml:
        raise _bad(url, "SDMX response contains a DOCTYPE or ENTITY declaration")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise _bad(url, f"SDMX response is not well-formed XML ({exc})") from None
    region = root.find(f".//{_S}ContentConstraint/{_S}CubeRegion")
    if root.tag != _MESSAGE + "Structure" or region is None:
        raise _bad(url, "expected an SDMX ContentConstraint with a CubeRegion")
    codes: dict[str, list[str]] = {}
    periods: tuple[str, str] | None = None
    for kv in region.findall(_C + "KeyValue"):
        rng = kv.find(_C + "TimeRange")
        if rng is not None:
            start = rng.findtext(_C + "StartPeriod") or ""
            end = rng.findtext(_C + "EndPeriod") or ""
            if start and end:
                periods = (start[:10], end[:10])
            continue
        codes[kv.get("id", "")] = [(v.text or "").strip() for v in kv.findall(_C + "Value")]
    return codes, periods


def _key(dataflow: str, version: str) -> str:
    return "sdmx-avail-" + dataflow.lower().replace("_", "-") + "-v" + version.replace(".", "-")


def available(dataflow: str, version: str, *, refresh: bool = False) -> Available:
    """The codes ``dataflow`` uses (cached for 7 days; ``refresh`` downloads again)."""
    key = _key(dataflow, version)
    entry = None if refresh else _cache.read(key)
    if entry is not None and _cache.is_fresh(entry, timedelta(days=CACHE_DAYS)):
        try:
            data = json.loads(entry.payload)
            return data["codes"], (tuple(data["periods"]) if data["periods"] else None)
        except (ValueError, KeyError, TypeError):
            pass  # unusable cache: download again
    url = f"{CONSTRAINT_BASE}/TR,{dataflow},{version}/all/all/all"
    codes, periods = parse_constraint(_sdmx._client().fetch_constraint(dataflow, version), url)
    payload = json.dumps({"codes": codes, "periods": periods}, ensure_ascii=False)
    _cache.write(key, payload, datetime.now(timezone.utc))
    return codes, periods
