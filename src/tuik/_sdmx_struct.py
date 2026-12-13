"""Read an SDMX data structure (DSD): dimensions, Turkish labels and code hierarchy.

Only what a tidy table needs is kept, and it is cached as JSON for 30 days.
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone

from tuik import _cache, _sdmx
from tuik._sdmx import STRUCT_BASE
from tuik.errors import ISSUES_HINT, TuikResponseError

__all__ = ["CACHE_DAYS", "STRUCT_BASE", "Dimension", "Structure", "parse_structure", "structure"]

CACHE_DAYS = 30
_MESSAGE = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message}"
_S = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure}"
_C = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/common}"
_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


@dataclass(frozen=True)
class Dimension:
    id: str
    name_tr: str
    labels: dict[str, str] = field(default_factory=dict)
    parents: dict[str, str] = field(default_factory=dict)  # code -> parent code


@dataclass(frozen=True)
class Structure:
    dimensions: list[Dimension]
    attributes: dict[str, dict[str, str]]  # attribute id -> code -> label
    name_tr: str


def _bad(url: str, problem: str) -> TuikResponseError:
    return TuikResponseError(f"{problem} (from {url}). {ISSUES_HINT}")


def _name(el: ET.Element) -> str:
    """Turkish name of ``el``, else English, else "" (TÜİK puts versions in some names)."""
    names = {n.get(_LANG): (n.text or "").strip() for n in el.findall(_C + "Name")}
    for name in (names.get("tr", ""), names.get("en", "")):
        if any(ch.isalpha() for ch in name):
            return name
    return ""


def _codelists(root: ET.Element) -> dict[str, tuple[dict[str, str], dict[str, str]]]:
    out: dict[str, tuple[dict[str, str], dict[str, str]]] = {}
    for cl in root.iter(_S + "Codelist"):
        labels: dict[str, str] = {}
        parents: dict[str, str] = {}
        for code in cl.findall(_S + "Code"):
            cid = code.get("id", "")
            labels[cid] = _name(code) or cid
            ref = code.find(f"{_S}Parent/Ref")
            if ref is not None and ref.get("id"):
                parents[cid] = ref.get("id", "")
        out[f"{cl.get('id')}({cl.get('version')})"] = (labels, parents)
        out.setdefault(cl.get("id", ""), (labels, parents))
    return out


def _concepts(root: ET.Element) -> dict[tuple[str, str], str]:
    out: dict[tuple[str, str], str] = {}
    for scheme in root.iter(_S + "ConceptScheme"):
        for concept in scheme.findall(_S + "Concept"):
            out[(scheme.get("id", ""), concept.get("id", ""))] = _name(concept)
    return out


def _component(
    comp: ET.Element,
    codelists: dict[str, tuple[dict[str, str], dict[str, str]]],
    concepts: dict[tuple[str, str], str],
) -> Dimension:
    cid = comp.get("id", "")
    ref = comp.find(f"{_S}ConceptIdentity/Ref")
    name = ""
    if ref is not None:
        name = concepts.get((ref.get("maintainableParentID", ""), ref.get("id", "")), "")
    labels: dict[str, str] = {}
    parents: dict[str, str] = {}
    enum = comp.find(f"{_S}LocalRepresentation/{_S}Enumeration/Ref")
    if enum is not None:
        key = f"{enum.get('id')}({enum.get('version')})"
        labels, parents = codelists.get(key) or codelists.get(enum.get("id", ""), ({}, {}))
    return Dimension(cid, name or cid, dict(labels), dict(parents))


def parse_structure(xml: str, url: str) -> Structure:
    """Parse an SDMX-ML 2.1 structure message holding one data structure."""
    if "<!DOCTYPE" in xml[:4096] or "<!ENTITY" in xml:
        raise _bad(url, "SDMX response contains a DOCTYPE or ENTITY declaration")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise _bad(url, f"SDMX response is not well-formed XML ({exc})") from None
    if root.tag != _MESSAGE + "Structure":
        raise _bad(url, f"expected an SDMX-ML 2.1 Structure message, got <{root.tag}>")
    dsd = root.find(f"{_MESSAGE}Structures/{_S}DataStructures/{_S}DataStructure")
    if dsd is None:
        raise _bad(url, "SDMX structure message has no DataStructure")
    codelists = _codelists(root)
    concepts = _concepts(root)
    dims = [
        _component(d, codelists, concepts)
        for d in dsd.iter(_S + "Dimension")  # TimeDimension is a different tag
    ]
    if not dims:
        raise _bad(url, "SDMX data structure has no dimensions")
    attributes = {
        a.get("id", ""): _component(a, codelists, concepts).labels
        for a in dsd.iter(_S + "Attribute")
    }
    return Structure(dims, attributes, _name(dsd))


def _key(dsd: str, version: str) -> str:
    return (
        "sdmx-struct-"
        + dsd.lower().replace("_", "-")
        + ("" if version == "" else "-v" + version.replace(".", "-"))
    )


def _from_json(payload: str) -> Structure:
    data = json.loads(payload)
    return Structure(
        [Dimension(**d) for d in data["dimensions"]], data["attributes"], data["name_tr"]
    )


def structure(dsd: str, version: str, *, refresh: bool = False) -> Structure:
    """The structure of ``dsd`` (cached for 30 days; ``refresh`` downloads again)."""
    key = _key(dsd, version)
    entry = None if refresh else _cache.read(key)
    if entry is not None and _cache.is_fresh(entry, timedelta(days=CACHE_DAYS)):
        try:
            return _from_json(entry.payload)
        except (ValueError, KeyError, TypeError):
            pass  # unusable cache: download again
    url = f"{STRUCT_BASE}/TR/{dsd}/{version}?references=children"
    result = parse_structure(_sdmx._client().fetch_structure(dsd, version), url)
    _cache.write(key, json.dumps(asdict(result), ensure_ascii=False), datetime.now(timezone.utc))
    return result
