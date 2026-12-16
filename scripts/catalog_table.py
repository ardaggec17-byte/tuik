"""Write the dataset catalog table of the READMEs and the site from registry.csv.

Run ``python scripts/catalog_table.py`` after editing ``src/tuik/data/registry.csv``;
``tests/test_readme_catalog.py`` fails while any of them is out of date.
"""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "src" / "tuik" / "data" / "registry.csv"
START = "<!-- catalog:start -->"
END = "<!-- catalog:end -->"
_TEXT = {
    "en": {
        "head": "| id | Data | Frequency | Levels | Years |",
        "annual": "annual",
        "monthly": "monthly",
        "country": "Türkiye",
        "province": "provinces",
        "title": "title_en",
        "files": ("README.md", "docs/en/datasets.md"),
    },
    "tr": {
        "head": "| id | Veri | Sıklık | Düzey | Yıllar |",
        "annual": "yıllık",
        "monthly": "aylık",
        "country": "Türkiye",
        "province": "il",
        "title": "title_tr",
        "files": ("README.tr.md", "docs/tr/datasets.md"),
    },
}


def render(lang: str) -> str:
    """The catalog table (Markdown) in ``lang`` ("en" or "tr")."""
    t = _TEXT[lang]
    lines = [t["head"], "|---|---|---|---|---|"]
    with REGISTRY.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if not row["frequency"]:
                continue  # reference tables such as provinces
            levels = ", ".join(t[x] for x in row["levels"].split(";"))
            lines.append(
                f"| `{row['id']}` | {row[t['title']]} | {t[row['frequency']]} "
                f"| {levels} | {row['coverage']} |"
            )
    return "\n".join(lines)


def section(text: str) -> str:
    """The part of a page between the catalog markers."""
    return text.split(START, 1)[1].split(END, 1)[0].strip()


def main() -> None:
    for lang, t in _TEXT.items():
        for file in t["files"]:
            path = ROOT / file
            text = path.read_text(encoding="utf-8")
            before, rest = text.split(START, 1)
            after = rest.split(END, 1)[1]
            path.write_text(f"{before}{START}\n{render(lang)}\n{END}{after}", encoding="utf-8")


if __name__ == "__main__":
    main()
