"""Build ``src/tuik/data/sdmx_catalog.csv`` from a local SDMX bulk-download folder.

Usage: python scripts/build_sdmx_catalog.py <bulk_dir>

Reads only local files (no network):

- ``<bulk_dir>/sdmx/dataflows.json``: the dataflow list (``/rest/dataflow/TR/all/latest``)
- ``<bulk_dir>/topics/dataflow_names_tr.json``: Turkish titles, ``{id: title}``
- ``<bulk_dir>/topics/DSD_*/dsd.xml``: the structure (its Turkish name is the topic)
- ``<bulk_dir>/topics/DSD_*/xml/<id>.xml``: downloaded data; its FREQ codes give
  ``frequency``, its size gives ``large``, and a flow with no file is ``no_data``

The csv holds metadata only, never TÜİK data.
"""

from __future__ import annotations

import csv
import json
import mmap
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src" / "tuik" / "data" / "sdmx_catalog.csv"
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
LARGE_BYTES = 100 * 1024 * 1024
FREQ_NAMES = {"A": "annual", "Q": "quarterly", "M": "monthly"}
_URN = re.compile(r"DataStructure=TR:([A-Za-z0-9_]+)\(([\d.]+)\)")
_FREQ = re.compile(rb'id="FREQ" value="([A-Z])"')
_SUFFIX = re.compile(
    r"(\s+için)?\s*veri\s+yap[ıi]s[ıi](n[ıi]n)?\s+tan[ıi]m[ıi](d[ıi]r)?\.?\s*(\(DSD\))?\s*$",
    re.IGNORECASE,
)
_XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


def _dsd_name_tr(path: Path) -> str:
    """Turkish name of the DataStructure in ``dsd.xml`` (English if no Turkish)."""
    for _event, el in ET.iterparse(path):
        if el.tag.endswith("}DataStructure"):
            names = {
                n.get(_XML_LANG): (n.text or "").strip() for n in el if n.tag.endswith("}Name")
            }
            # TÜİK fills some Turkish names with a version number ("1.1"): skip those
            for name in (names.get("tr", ""), names.get("en", "")):
                if any(ch.isalpha() for ch in name):
                    return _SUFFIX.sub("", name).strip()
            return ""
    return ""


def _frequency(path: Path) -> str:
    if path.stat().st_size == 0:
        return ""
    with path.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
        codes = {c.decode() for c in _FREQ.findall(m)}
    if not codes:
        return ""
    if len(codes) > 1:
        return "mixed"
    return FREQ_NAMES.get(codes.pop(), "")


def build(bulk: Path) -> list[dict[str, str]]:
    flows = json.loads((bulk / "sdmx" / "dataflows.json").read_text(encoding="utf-8"))
    names_tr = json.loads((bulk / "topics" / "dataflow_names_tr.json").read_text(encoding="utf-8"))
    topics: dict[str, str] = {}
    rows = []
    for fl in flows["data"]["dataflows"]:
        m = _URN.search(fl["structure"])
        if m is None:
            raise SystemExit(f"no DSD in {fl['id']}: {fl['structure']}")
        dsd, dsd_version = m.groups()
        folder = bulk / "topics" / dsd
        if dsd not in topics:
            topics[dsd] = _dsd_name_tr(folder / "dsd.xml")
        data = folder / "xml" / f"{fl['id']}.xml"
        have = data.is_file()
        rows.append(
            {
                "id": fl["id"],
                "version": fl["version"],
                "dsd": dsd,
                "dsd_version": dsd_version,
                "title_tr": names_tr.get(fl["id"], ""),
                "title_en": fl.get("names", {}).get("en") or fl.get("name", ""),
                "topic_tr": topics[dsd],
                "frequency": _frequency(data) if have else "",
                "no_data": str(not have),
                "large": str(have and data.stat().st_size > LARGE_BYTES),
            }
        )
    return sorted(rows, key=lambda r: r["id"])


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    rows = build(Path(sys.argv[1]))
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} dataflows -> {OUT}")


if __name__ == "__main__":
    main()
