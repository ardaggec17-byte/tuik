"""Read an SDMX data structure (DSD): dimensions, Turkish labels and code hierarchy.

Only what a tidy table needs is kept, and it is cached as JSON for 30 days.
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone

from tuik import _cache, _fetch, _sdmx
from tuik._sdmx import STRUCT_BASE
from tuik.errors import ISSUES_HINT, TuikConnectionError, TuikResponseError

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
    name_en: str = ""
    labels_en: dict[str, str] = field(default_factory=dict)

    def name(self, lang: str = "tr") -> str:
        """The dimension's name in ``lang`` ("tr" or "en"), Turkish if TÜİK gives no English."""
        return (self.name_en if lang == "en" else "") or self.name_tr

    def label(self, code: str, lang: str = "tr") -> str:
        """The label of ``code`` in ``lang``: English, else Turkish, else the code itself."""
        if lang == "en" and self.labels_en.get(code):
            return self.labels_en[code]
        return self.labels.get(code) or code


@dataclass(frozen=True)
class Structure:
    dimensions: list[Dimension]
    attributes: dict[str, dict[str, str]]  # attribute id -> code -> label
    name_tr: str
    attributes_en: dict[str, dict[str, str]] = field(default_factory=dict)


def _bad(url: str, problem: str) -> TuikResponseError:
    return TuikResponseError(f"{problem} (from {url}). {ISSUES_HINT}")


def _name(el: ET.Element, lang: str = "tr") -> str:
    """Name of ``el`` in ``lang``; for Turkish, English when there is none.

    Names without a letter are ignored (TÜİK puts versions in some names).
    """
    names = {n.get(_LANG): (n.text or "").strip() for n in el.findall(_C + "Name")}
    order = ("tr", "en") if lang == "tr" else (lang,)
    for name in (names.get(k, "") for k in order):
        if any(ch.isalpha() for ch in name):
            return name
    return ""


_Codes = tuple[dict[str, str], dict[str, str], dict[str, str]]  # labels tr, labels en, parents


def _codelists(root: ET.Element) -> dict[str, _Codes]:
    out: dict[str, _Codes] = {}
    for cl in root.iter(_S + "Codelist"):
        labels: dict[str, str] = {}
        labels_en: dict[str, str] = {}
        parents: dict[str, str] = {}
        for code in cl.findall(_S + "Code"):
            cid = code.get("id", "")
            labels[cid] = _name(code) or cid
            english = _name(code, "en")
            if english:
                labels_en[cid] = english
            ref = code.find(f"{_S}Parent/Ref")
            if ref is not None and ref.get("id"):
                parents[cid] = ref.get("id", "")
        out[f"{cl.get('id')}({cl.get('version')})"] = (labels, labels_en, parents)
        out.setdefault(cl.get("id", ""), (labels, labels_en, parents))
    return out


def _concepts(root: ET.Element) -> dict[tuple[str, str], tuple[str, str]]:
    out: dict[tuple[str, str], tuple[str, str]] = {}
    for scheme in root.iter(_S + "ConceptScheme"):
        for concept in scheme.findall(_S + "Concept"):
            key = (scheme.get("id", ""), concept.get("id", ""))
            out[key] = (_name(concept), _name(concept, "en"))
    return out


def _component(
    comp: ET.Element,
    codelists: dict[str, _Codes],
    concepts: dict[tuple[str, str], tuple[str, str]],
) -> Dimension:
    cid = comp.get("id", "")
    ref = comp.find(f"{_S}ConceptIdentity/Ref")
    name, name_en = "", ""
    if ref is not None:
        key = (ref.get("maintainableParentID", ""), ref.get("id", ""))
        name, name_en = concepts.get(key, ("", ""))
    labels: dict[str, str] = {}
    labels_en: dict[str, str] = {}
    parents: dict[str, str] = {}
    enum = comp.find(f"{_S}LocalRepresentation/{_S}Enumeration/Ref")
    if enum is not None:
        key_v = f"{enum.get('id')}({enum.get('version')})"
        labels, labels_en, parents = codelists.get(key_v) or codelists.get(
            enum.get("id", ""), ({}, {}, {})
        )
    return Dimension(cid, name or cid, dict(labels), dict(parents), name_en, dict(labels_en))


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
    attrs = [_component(a, codelists, concepts) for a in dsd.iter(_S + "Attribute")]
    attributes = {a.id: a.labels for a in attrs}
    attributes_en = {a.id: a.labels_en for a in attrs}
    return Structure(dims, attributes, _name(dsd), attributes_en)


def _key(dsd: str, version: str) -> str:
    return (
        "sdmx-struct2-"
        + dsd.lower().replace("_", "-")
        + ("" if version == "" else "-v" + version.replace(".", "-"))
    )


def _from_json(payload: str) -> Structure:
    data = json.loads(payload)
    return Structure(
        [Dimension(**d) for d in data["dimensions"]],
        data["attributes"],
        data["name_tr"],
        data.get("attributes_en", {}),
    )


def structure(dsd: str, version: str, *, refresh: bool = False) -> Structure:
    """The structure of ``dsd`` (cached for 30 days; ``refresh`` downloads again).

    An older copy is used, with a warning, when TÜİK cannot be reached.
    """
    key = _key(dsd, version)
    entry = _cache.read(key)
    cached: Structure | None = None
    if entry is not None:
        try:
            cached = _from_json(entry.payload)
        except (ValueError, KeyError, TypeError):
            pass  # unusable cache: download again
        if (
            cached is not None
            and not refresh
            and _cache.is_fresh(entry, timedelta(days=CACHE_DAYS))
        ):
            return cached
    url = f"{STRUCT_BASE}/TR/{dsd}/{version}?references=children"
    try:
        xml = _sdmx._client().fetch_structure(dsd, version)
    except TuikConnectionError:
        if entry is None or cached is None:
            raise
        _fetch.note_stale(key, entry.retrieved_at)
        return cached
    result = parse_structure(xml, url)
    _cache.write(key, json.dumps(asdict(result), ensure_ascii=False), datetime.now(timezone.utc))
    return result
