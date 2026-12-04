"""Synthetic SDMX-ML 2.1 Generic responses for tests (no TÜİK data is stored)."""

from __future__ import annotations

from xml.sax.saxutils import quoteattr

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
