"""Cut small regression fixtures out of a bulk download of TÜİK's SDMX tables.

Usage: python scripts/build_regression_fixtures.py <bulk-dir>

<bulk-dir> holds one folder per DSD with ``dsd.xml`` and ``xml/<DATAFLOW>.xml``
(the full ``/all`` responses). Each case keeps the series it names, untouched,
and the DSD keeps only the codes those series use, their ancestors and the
concepts its components name, so the
fixtures stay a few hundred KB while the values stay exactly as TÜİK sent them.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "sdmx_regression"

# case -> (DSD folder, dataflow, {dimension: kept codes}); an empty dict keeps every series.
CASES: dict[str, tuple[str, str, dict[str, set[str]]]] = {
    # 2002 sea share published as 74.8% where the volumes give 35.5%.
    "atiksu": ("DSD_SU_ATIKSU_ISTATISTIKLERI", "DF_SU_ATIKSU_ALICI_ORTAM_BELEDIYE_SEBEKE_V1", {}),
    # 2024 value added: G47 below the sum of G471-G479, and G above G45+G46+G47.
    "efgtg": (
        "DSD_YILLIK_SANAYI_VE_HIZMET_IST",
        "DF_YAPISAL_EFGTG",
        {
            "TEMEL_GOSTERGE_YILLIK_SANAYI_VE_HIZMET": {"9"},
            "ACTIVITY_NACE_REV2": {"G", "G45", "G46", "G47"} | {f"G47{i}" for i in range(1, 10)},
        },
    ),
    # Mining (B) trade receivables and payables: their contra accounts marked "(-)"
    # must be subtracted, or 2012, 2013 and 2022 look inconsistent.
    "bilanco": (
        "DSD_SEKTOR_BILANCOLARI",
        "DF_BILANCO_HESAPLAR_NACEREV2",
        {
            "FAALIYET_NACE_REV2": {"B"},
            "BILANCO_HESAP": {
                f"{total}{part}"
                for total, n in [
                    ("AKTIF_II_A", 6),
                    ("PASIF_III_B", 5),
                    ("PASIF_III_C", 6),
                    ("PASIF_IV_B", 5),
                    ("PASIF_IV_C", 6),
                ]
                for part in ["", *(f"_{i}" for i in range(1, n + 1))]
            },
        },
    ),
    # 2024 sent twice: a confidential observation without a value, then the value.
    "uhti": (
        "DSD_ULUSLARARASI_HIZMET_TICARET",
        "DF_UHTI_COGRAFI_C",
        {"TICARET_ORTAGI": {"label:Ermenistan"}},
    ),
    # Türkiye next to its 12 NUTS-1 regions.
    "olum_ibbs": ("DSD_OLUM_OLUMNEDENI_INTIHAR", "DF_OLUM_BOH_IBBS1_C", {}),
}

_SERIES = re.compile(r"<generic:Series>.*?</generic:Series>", re.DOTALL)
_KEY_VALUE = re.compile(r'<generic:Value id="([^"]+)" value="([^"]*)"')
_CODE = re.compile(r'<structure:Code id="([^"]+)"[^>]*>.*?</structure:Code>', re.DOTALL)
_PARENT = re.compile(r'<structure:Parent>\s*<Ref id="([^"]+)"')
_CONCEPT = re.compile(r'<structure:Concept id="([^"]+)"[^>]*>.*?</structure:Concept>', re.DOTALL)
_CONCEPT_REF = re.compile(r'<structure:ConceptIdentity>\s*<Ref id="([^"]+)"')
_TR_NAME = re.compile(r'<common:Name xml:lang="tr">([^<]*)</common:Name>')


def _resolve(dsd: str, keep: dict[str, set[str]]) -> dict[str, set[str]]:
    """Turn ``label:<Turkish name>`` entries into codes."""
    out: dict[str, set[str]] = {}
    for dim, codes in keep.items():
        out[dim] = set()
        for c in codes:
            if not c.startswith("label:"):
                out[dim].add(c)
                continue
            label = c[len("label:") :]
            hits = {
                m.group(1) for m in _CODE.finditer(dsd) if label in _TR_NAME.findall(m.group(0))
            }
            if not hits:
                raise SystemExit(f"no code labelled {label!r}")
            out[dim] |= hits
    return out


def _cut_data(xml: str, keep: dict[str, set[str]]) -> tuple[str, set[str]]:
    kept: list[str] = []
    used: set[str] = set()
    for m in _SERIES.finditer(xml):
        key = dict(_KEY_VALUE.findall(m.group(0).split("</generic:SeriesKey>")[0]))
        if all(key.get(dim) in codes for dim, codes in keep.items()):
            kept.append(m.group(0))
            used |= set(key.values())
    if not kept:
        raise SystemExit("no series kept")
    first, last = _SERIES.search(xml), list(_SERIES.finditer(xml))[-1]
    assert first is not None
    return xml[: first.start()] + "".join(kept) + xml[last.end() :], used


def _cut_dsd(dsd: str, used: set[str]) -> str:
    parents = {m.group(1): _PARENT.findall(m.group(0)) for m in _CODE.finditer(dsd)}
    keep = set()
    todo = list(used)
    while todo:
        c = todo.pop()
        if c in keep:
            continue
        keep.add(c)
        todo.extend(parents.get(c, []))
    dsd = _CODE.sub(lambda m: m.group(0) if m.group(1) in keep else "", dsd)
    concepts = set(_CONCEPT_REF.findall(dsd))
    return _CONCEPT.sub(lambda m: m.group(0) if m.group(1) in concepts else "", dsd)


def main(bulk: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for case, (dsd_dir, flow, keep) in CASES.items():
        dsd = (bulk / dsd_dir / "dsd.xml").read_text(encoding="utf-8")
        data = (bulk / dsd_dir / "xml" / f"{flow}.xml").read_text(encoding="utf-8")
        cut, used = _cut_data(data, _resolve(dsd, keep))
        (OUT / f"{case}.data.xml").write_text(cut, encoding="utf-8")
        (OUT / f"{case}.dsd.xml").write_text(_cut_dsd(dsd, used), encoding="utf-8")
        print(case, flow, f"{len(cut) // 1000} KB data")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
