"""The list of TÜİK's SDMX tables (dataflows): metadata only, never data.

The package brings a list; :func:`update_catalog` downloads today's from TÜİK and keeps
it in the cache, where this version of tuik uses it instead. Refresh the bundled list
with ``python scripts/update_sdmx_catalog.py``.
"""

from __future__ import annotations

import difflib
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from importlib import resources
from io import StringIO

import pandas as pd

from tuik import _cache, _sdmx
from tuik._version import __version__
from tuik.errors import ISSUES_HINT, TuikResponseError

CACHE_KEY = "sdmx-catalog"
COLUMNS = [
    "id",
    "version",
    "dsd",
    "dsd_version",
    "title_tr",
    "title_en",
    "topic_tr",
    "frequency",
    "no_data",
    "large",
]
CHANGE_COLUMNS = ["id", "change", "title_tr", "title_en", "detail"]
_COMPARED = {
    "version": "version",
    "dsd": "structure",
    "dsd_version": "structure version",
    "title_tr": "Turkish title",
    "title_en": "English title",
}
_LISTED = 10
_S = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure}"
_C = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/common}"
_XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
_SUFFIX = re.compile(
    r"(\s+için)?\s*veri\s+yap[ıi]s[ıi](n[ıi]n)?\s+tan[ıi]m[ıi](d[ıi]r)?\.?\s*(\(DSD\))?\s*$",
    re.IGNORECASE,
)

_CATALOG: pd.DataFrame | None = None
_UPDATED: tuple[tuple[str, int], pd.DataFrame | None] | None = None


def _table(csv_text: str) -> pd.DataFrame:
    table = pd.read_csv(StringIO(csv_text), dtype=str, keep_default_na=False)
    if list(table.columns) != COLUMNS:
        raise ValueError("not an SDMX catalog")
    for col in ("no_data", "large"):
        table[col] = table[col] == "True"
    return table


def _bundled() -> pd.DataFrame:
    global _CATALOG
    if _CATALOG is None:
        path = resources.files("tuik").joinpath("data").joinpath("sdmx_catalog.csv")
        _CATALOG = _table(path.read_text(encoding="utf-8"))
    return _CATALOG


def _updated() -> pd.DataFrame | None:
    """The list kept by ``update_catalog()``, if this tuik version wrote it."""
    global _UPDATED
    path = _cache.cache_dir() / f"{CACHE_KEY}.json"
    try:
        stamp = (f"{path}|{__version__}", path.stat().st_mtime_ns)
    except OSError:
        return None
    if _UPDATED is None or _UPDATED[0] != stamp:
        table = None
        entry = _cache.read(CACHE_KEY)
        try:
            data = json.loads(entry.payload) if entry else {}
            if data.get("tuik_version") == __version__:
                table = _table(data["csv"])
        except (ValueError, KeyError, TypeError, AttributeError):
            table = None  # unusable: the bundled list is used
        _UPDATED = (stamp, table)
    return _UPDATED[1]


def current() -> pd.DataFrame:
    """The list in use, shared: the same object until the list changes. Do not modify."""
    updated = _updated()
    return _bundled() if updated is None else updated


def sdmx_catalog() -> pd.DataFrame:
    """One row per SDMX table: id, version, structure, titles, topic, frequency, flags."""
    out: pd.DataFrame = current().copy()
    return out


def flow(dataflow: str) -> pd.Series:
    """The catalog row of SDMX table ``dataflow`` (case-insensitive); unknown ids raise."""
    if not isinstance(dataflow, str):
        raise TypeError(f"SDMX table id must be a str, not {type(dataflow).__name__}")
    table = sdmx_catalog()
    by_key = {i.upper(): i for i in table["id"]}
    key = dataflow.strip().upper()
    if key not in by_key:
        msg = f"Unknown SDMX table {dataflow!r}."
        close = difflib.get_close_matches(key, list(by_key), n=3, cutoff=0.6)
        if close:
            msg += " Did you mean: " + ", ".join(by_key[k] for k in close) + "?"
        else:
            msg += " See tuik.search()."
        msg += " If TÜİK added it recently, run tuik.update_catalog()."
        raise ValueError(msg)
    row: pd.Series = table[table["id"] == by_key[key]].iloc[0]
    return row


# --- TÜİK's own list ---------------------------------------------------------------


def _bad(url: str, problem: str) -> TuikResponseError:
    return TuikResponseError(f"{problem} (from {url}). {ISSUES_HINT}")


def _root(xml: str, url: str) -> ET.Element:
    if "<!DOCTYPE" in xml[:4096] or "<!ENTITY" in xml:
        raise _bad(url, "SDMX response contains a DOCTYPE or ENTITY declaration")
    try:
        return ET.fromstring(xml)
    except ET.ParseError as exc:
        raise _bad(url, f"SDMX response is not well-formed XML ({exc})") from None


def _names(el: ET.Element) -> dict[str, str]:
    return {n.get(_XML_LANG, ""): (n.text or "").strip() for n in el.findall(_C + "Name")}


def parse_flows(xml: str, url: str) -> list[dict[str, str]]:
    """Id, version, structure and titles of every table in a dataflow list."""
    rows = []
    for el in _root(xml, url).iter(_S + "Dataflow"):
        ref = el.find(f"{_S}Structure/Ref")
        if ref is None:
            raise _bad(url, f"no structure for table {el.get('id')}")
        names = _names(el)
        rows.append(
            {
                "id": el.get("id", ""),
                "version": el.get("version", "1.0"),
                "dsd": ref.get("id", ""),
                "dsd_version": ref.get("version", "1.0"),
                "title_tr": names.get("tr", ""),
                "title_en": names.get("en", ""),
            }
        )
    return rows


def topic_name(names: dict[str, str]) -> str:
    """A structure's name without "Veri Yapısı Tanımı"; Turkish, else English.

    TÜİK fills some names with a version number ("1.1"); those are skipped.
    """
    for name in (names.get("tr", ""), names.get("en", "")):
        if any(ch.isalpha() for ch in name):
            return _SUFFIX.sub("", name).strip()
    return ""


def parse_topics(xml: str, url: str) -> dict[str, dict[str, str]]:
    """Names by language of every data structure in a structure list."""
    return {el.get("id", ""): _names(el) for el in _root(xml, url).iter(_S + "DataStructure")}


def merge(
    old: pd.DataFrame, flows: list[dict[str, str]], structures: dict[str, dict[str, str]]
) -> pd.DataFrame:
    """TÜİK's list with what it does not say (topic, frequency, flags) from ``old``."""
    known = {r["id"]: r for r in old.to_dict("records")}
    topics = dict(zip(old["dsd"], old["topic_tr"]))
    rows = []
    for new in flows:
        before = known.get(new["id"], {})
        topic = topics.get(new["dsd"]) or topic_name(structures.get(new["dsd"], {}))
        same = before.get("version") == new["version"]
        rows.append(
            {
                **new,
                "topic_tr": topic or new["dsd"],
                "frequency": before.get("frequency", ""),
                # an empty table may have been filled by its new version
                "no_data": bool(before.get("no_data", False)) and same,
                "large": bool(before.get("large", False)),
            }
        )
    out = pd.DataFrame(rows, columns=COLUMNS).astype({"no_data": bool, "large": bool})
    return out.sort_values("id", ignore_index=True)


def changes(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """One row per table that is new, removed or updated."""
    before = {str(r["id"]): r for r in old.to_dict("records")}
    after = {str(r["id"]): r for r in new.to_dict("records")}
    rows = []
    for kind, ids in (
        ("new", sorted(after.keys() - before.keys())),
        ("removed", sorted(before.keys() - after.keys())),
        ("updated", sorted(after.keys() & before.keys())),
    ):
        for i in ids:
            row = after.get(i) or before[i]
            detail = ""
            if kind == "updated":
                detail = "; ".join(
                    f"{label} {before[i][col]} → {after[i][col]}"
                    for col, label in _COMPARED.items()
                    if before[i][col] != after[i][col]
                )
                if not detail:
                    continue
            rows.append((i, kind, row["title_tr"], row["title_en"], detail))
    return pd.DataFrame(rows, columns=CHANGE_COLUMNS)


def download(old: pd.DataFrame) -> pd.DataFrame:
    """Today's list from TÜİK (two requests), completed from ``old``."""
    client = _sdmx._client()
    flows = parse_flows(client.fetch_dataflows(), _sdmx.FLOWS_URL)
    if len(flows) < len(old) / 2:
        raise _bad(_sdmx.FLOWS_URL, f"TÜİK's list has only {len(flows)} tables, not {len(old)}")
    structures = parse_topics(client.fetch_structure_names(), _sdmx.STRUCT_NAMES_URL)
    return merge(old, flows, structures)


def summary(found: pd.DataFrame) -> str:
    """ "51 new, 3 removed, 1 updated"."""
    counts = found["change"].value_counts()
    return ", ".join(f"{counts[k]} {k}" for k in ("new", "removed", "updated") if k in counts)


def update_catalog() -> pd.DataFrame:
    """Get TÜİK's current list of SDMX tables, for tables newer than this package.

    TÜİK adds, renames and removes tables between releases of tuik. The downloaded
    list is kept in the cache; ``search()``, ``get()`` and ``sdmx_info()`` use it until
    you upgrade tuik or call ``clear_cache()``. Returns one row per difference from the
    list used so far: ``id``, ``change`` (``"new"``, ``"removed"`` or ``"updated"``),
    ``title_tr``, ``title_en`` and ``detail``; prints a short summary.

    Needs your own free TÜİK API key in ``TUIK_API_KEY``. Two small requests, no data.
    """
    old = sdmx_catalog()
    new = download(old)
    found = changes(old, new)
    payload = json.dumps(
        {"tuik_version": __version__, "csv": new.to_csv(index=False)}, ensure_ascii=False
    )
    _cache.write(CACHE_KEY, payload, datetime.now(timezone.utc))
    if found.empty:
        print(f"The list of SDMX tables is up to date ({len(new)} tables).")
        return found
    print(f"{len(new)} SDMX tables: {summary(found)}")
    for row in found.head(_LISTED).to_dict("records"):
        detail = f" ({row['detail']})" if row["detail"] else ""
        print(f"  {row['change']}: {row['id']} — {row['title_tr']}{detail}")
    if len(found) > _LISTED:
        print(f"  … and {len(found) - _LISTED} more in the returned table")
    return found
