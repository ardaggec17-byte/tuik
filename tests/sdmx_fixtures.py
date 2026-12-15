"""Synthetic SDMX-ML 2.1 Generic responses for tests (no TÜİK data is stored)."""

from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import quoteattr

from tuik import _sdmx
from tuik._sdmx_struct import parse_structure
from tuik.errors import TuikConnectionError

MESSAGE_NS = "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message"
GENERIC_NS = "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/data/generic"

Series = tuple[dict[str, str], dict[str, "str | None"]]


def make_generic(series: list[Series], *, root: str = "GenericData", doctype: bool = False) -> str:
    """Build a Generic data message; a ``None`` value gives an ``Obs`` without ``ObsValue``."""
    parts = ['<?xml version="1.0" encoding="utf-8"?>']
    if doctype:
        parts.append('<!DOCTYPE x [<!ENTITY e "boom">]>')
    parts.append(
        f'<message:{root} xmlns:message="{MESSAGE_NS}" xmlns:generic="{GENERIC_NS}">'
        "<message:Header><message:ID>TEST</message:ID></message:Header>"
        '<message:DataSet action="Information">'
    )
    for key, obs in series:
        parts.append("<generic:Series><generic:SeriesKey>")
        parts.extend(
            f"<generic:Value id={quoteattr(k)} value={quoteattr(v)} />" for k, v in key.items()
        )
        parts.append("</generic:SeriesKey>")
        for time, value in obs.items():
            parts.append(f'<generic:Obs><generic:ObsDimension id="TIME_PERIOD" value="{time}" />')
            if value is not None:
                parts.append(f"<generic:ObsValue value={quoteattr(value)} />")
            parts.append("</generic:Obs>")
        parts.append("</generic:Series>")
    parts.append(f"</message:DataSet></message:{root}>")
    return "".join(parts)


def months(start: str, end: str) -> list[str]:
    """``YYYY-MM`` strings from ``start`` to ``end`` inclusive."""
    y, m = map(int, start.split("-"))
    ey, em = map(int, end.split("-"))
    out = []
    while (y, m) <= (ey, em):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


# --- the real wastewater table (tests/fixtures/sdmx_regression/atiksu.*) ------

ATIKSU = "DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1"
FIX = Path(__file__).parent / "fixtures"
REG = FIX / "sdmx_regression"
_SERIES = re.compile(r"<generic:Series>.*?</generic:Series>", re.DOTALL)
_KEY_VALUE = re.compile(r'<generic:Value id="([^"]+)" value="([^"]*)"')


class AtiksuFake:
    """Answers like TÜİK: a series key returns only the matching series."""

    def __init__(self) -> None:
        self.data_calls: list[tuple[str, str, str]] = []
        self.constraint_calls = 0
        self.missing = False
        self.offline = False

    def _reach(self) -> None:
        if self.offline:
            raise TuikConnectionError("down")

    def fetch_data(
        self,
        dataflow: str,
        key: str = "all",
        version: str = "1.0",
        *,
        progress: bool = False,
        years: tuple[int | None, int | None] | None = None,  # ignored: all years returned
        compact: bool = False,  # ignored: TÜİK may answer in either form
    ) -> str:
        self._reach()
        self.data_calls.append((dataflow, key, version))
        xml = (REG / "atiksu.data.xml").read_text(encoding="utf-8")
        if key == "all":
            return xml
        if self.missing:
            raise _sdmx.NotFound("HTTP 404 from u")
        struct = parse_structure((REG / "atiksu.dsd.xml").read_text(encoding="utf-8"), "u")
        wanted = {d.id: set(p.split("+")) for d, p in zip(struct.dimensions, key.split("."))}

        def keep(m: re.Match[str]) -> str:
            head = m.group(0).split("</generic:SeriesKey>")[0]
            ok = all(v in wanted.get(k, {v}) for k, v in _KEY_VALUE.findall(head))
            return m.group(0) if ok else ""

        return _SERIES.sub(keep, xml)

    def fetch_structure(self, dsd: str, version: str) -> str:
        self._reach()
        return (REG / "atiksu.dsd.xml").read_text(encoding="utf-8")

    def fetch_constraint(self, dataflow: str, version: str) -> str:
        self._reach()
        self.constraint_calls += 1
        return (FIX / "sdmx_constraint" / "atiksu.xml").read_text(encoding="utf-8")
